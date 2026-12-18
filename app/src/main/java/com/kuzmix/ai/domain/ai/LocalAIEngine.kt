package com.kuzmix.ai.domain.ai

import android.content.Context
import android.net.Uri
import android.util.Log
import com.google.mediapipe.tasks.genai.llminference.LlmInference
import com.kuzmix.ai.domain.model.ChatMessage
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import java.io.IOException
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

/**
 * On-device generative engine backed by MediaPipe Tasks GenAI (llama.cpp
 * under the hood). Loads a user-imported .task / .gguf model from private
 * storage and runs inference fully offline. When no model is installed it
 * reports unavailable so [AIRepository] falls back to the knowledge engine.
 */
class LocalAIEngine(
    context: Context,
    private val modelFileManager: ModelFileManager,
    private val persistPath: suspend (String?) -> Unit = {}
) : AIEngine {

    private val appContext = context.applicationContext
    private val mutex = Mutex()

    @Volatile
    private var llm: LlmInference? = null

    /** Active streaming sink; set only while [generateStream] is awaiting a result. */
    @Volatile
    private var streamSink: StreamSink? = null

    private val _statusFlow = MutableStateFlow(ModelStatus.NOT_INSTALLED)
    val statusFlow: StateFlow<ModelStatus> = _statusFlow.asStateFlow()

    private val _modelFileLabel = MutableStateFlow<String?>(null)
    val modelFileLabel: StateFlow<String?> = _modelFileLabel.asStateFlow()

    val modelStatus: ModelStatus
        get() = _statusFlow.value

    var modelPath: String? = null
        private set

    override val engineName: String = "Local Model"
    override val isLocal: Boolean = true
    override val isAvailable: Boolean
        get() = llm != null && _statusFlow.value == ModelStatus.READY

    /** Restore a previously imported model at app start. */
    suspend fun loadIfPresent(path: String) {
        if (llm != null) return
        if (!modelFileManager.exists(path)) return
        loadModel(path)
    }

    suspend fun loadModel(path: String) = withContext(Dispatchers.IO) {
        mutex.withLock {
            if (llm != null && modelPath == path) return@withLock
            _statusFlow.value = ModelStatus.LOADING
            _modelFileLabel.value = modelFileManager.describe(path)
            try {
                unloadLocked()
                val options = LlmInference.LlmInferenceOptions.builder()
                    .setModelPath(path)
                    .setMaxTokens(MAX_TOKENS)
                    .setMaxTopK(TOP_K)
                    .setResultListener { result, done ->
                        val sink = streamSink
                        if (sink != null) {
                            if (done) {
                                streamSink = null
                                sink.onDone(result)
                            } else if (result.isNotEmpty()) {
                                sink.onPartial(result)
                            }
                        }
                    }
                    .setErrorListener { err ->
                        val sink = streamSink
                        streamSink = null
                        sink?.onError(err)
                    }
                    .build()
                llm = LlmInference.createFromOptions(appContext, options)
                modelPath = path
                _statusFlow.value = ModelStatus.READY
                persistPath(path)
                Log.i(TAG, "model loaded: $path")
            } catch (t: Throwable) {
                Log.e(TAG, "model load failed", t)
                llm = null
                modelPath = null
                // Do not leave the Profile stuck on "Model Error"; report NOT_INSTALLED
                // and let importModel explain why (e.g. .gguf is not supported).
                _statusFlow.value = ModelStatus.NOT_INSTALLED
                _modelFileLabel.value = null
                // Clean up a stale persisted path from an earlier (GGUF) import.
                try {
                    if (!path.lowercase().endsWith(".task")) modelFileManager.delete(path)
                    persistPath(null)
                } catch (_: Throwable) {
                }
            }
        }
    }

    suspend fun importModel(uri: Uri): ImportResult = withContext(Dispatchers.IO) {
        try {
            // Android's MediaPipe runtime loads Gemma .task bundles only.
            // Reject .gguf before copying gigabytes that could never load.
            val displayName = appContext.contentResolver.query(
                uri, arrayOf(android.provider.OpenableColumns.DISPLAY_NAME), null, null, null
            )?.use { c -> if (c.moveToFirst()) c.getString(0) else null }
                ?: uri.lastPathSegment.orEmpty()
            if (!displayName.lowercase().endsWith(".task")) {
                return@withContext ImportResult.Failure(
                    "Android loads Gemma .task bundles only (e.g. Gemma3-1B-IT q4, ~555 MB, " +
                    "from litert-community/Gemma3-1B-IT). Qwen/Llama .gguf files work in the " +
                    "Kuzmix desktop app, not on Android."
                )
            }
            val file = modelFileManager.importFromUri(uri)
            loadModel(file.absolutePath)
            if (_statusFlow.value == ModelStatus.READY) {
                ImportResult.Success(modelFileManager.describe(file.absolutePath) ?: file.name)
            } else {
                modelFileManager.delete(file.absolutePath)
                ImportResult.Failure(
                    "The .task model could not be loaded on this phone. Try the q4 Gemma3-1B-IT " +
                    ".task from litert-community, or keep using the offline knowledge engine."
                )
            }
        } catch (io: IOException) {
            ImportResult.Failure("Could not copy the model file: ${io.message ?: "storage error"}")
        } catch (t: Throwable) {
            Log.e(TAG, "import failed", t)
            ImportResult.Failure("Import failed: ${t.message}")
        }
    }

    suspend fun removeModel() = withContext(Dispatchers.IO) {
        mutex.withLock {
            unloadLocked()
            modelPath?.let { modelFileManager.delete(it) }
            modelPath = null
            _modelFileLabel.value = null
            _statusFlow.value = ModelStatus.NOT_INSTALLED
            persistPath(null)
        }
    }

    override suspend fun generateResponse(
        query: String,
        history: List<ChatMessage>
    ): String = withContext(Dispatchers.Default) {
        val model = llm ?: return@withContext ""
        mutex.withLock {
            // MediaPipe's LLM task API must be invoked from the main thread.
            withContext(Dispatchers.Main.immediate) { model.generateResponse(query) }
        }
    }

    /** Streaming generation; [onPartial] receives the answer built so far. */
    suspend fun generateStream(prompt: String, onPartial: (String) -> Unit): String {
        val model = llm ?: throw IllegalStateException("Local model is not loaded")
        return mutex.withLock {
            try {
                // MediaPipe requires the main thread for generateResponseAsync;
                // from a background dispatcher the result callback never fires.
                withContext(Dispatchers.Main.immediate) {
                    suspendCancellableCoroutine { cont ->
                        streamSink = StreamSink(
                            onPartial = { s -> if (cont.isActive) onPartial(s) },
                            onDone = { s -> if (cont.isActive) cont.resume(s) },
                            onError = { e -> if (cont.isActive) cont.resumeWithException(e) }
                        )
                        try {
                            model.generateResponseAsync(prompt)
                        } catch (t: Throwable) {
                            streamSink = null
                            if (cont.isActive) cont.resumeWithException(t)
                        }
                    }
                }
            } finally {
                streamSink = null
            }
        }
    }

    private class StreamSink(
        val onPartial: (String) -> Unit,
        val onDone: (String) -> Unit,
        val onError: (Throwable) -> Unit
    )

    private fun unloadLocked() {
        try {
            llm?.close()
        } catch (t: Throwable) {
            Log.w(TAG, "llm close failed", t)
        }
        llm = null
    }

    sealed class ImportResult {
        data class Success(val modelLabel: String) : ImportResult()
        data class Failure(val reason: String) : ImportResult()
    }

    enum class ModelStatus {
        NOT_INSTALLED,
        LOADING,
        READY,
        ERROR
    }

    companion object {
        private const val TAG = "LocalAIEngine"
        private const val MAX_TOKENS = 512
        private const val TOP_K = 40
    }
}
