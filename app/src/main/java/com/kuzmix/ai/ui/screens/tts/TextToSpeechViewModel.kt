package com.kuzmix.ai.ui.screens.tts

import android.content.Context
import android.os.Bundle
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import android.speech.tts.Voice
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import java.util.Locale

/** One selectable system voice, flattened for the UI. */
data class VoiceOption(
    val name: String,
    val label: String,
    val detail: String,
    val requiresNetwork: Boolean
)

data class TtsUiState(
    val isReady: Boolean = false,
    val initError: String? = null,
    val text: String = "",
    val voices: List<VoiceOption> = emptyList(),
    val selectedVoice: String? = null,
    val rate: Float = 1.0f,
    val pitch: Float = 1.0f,
    val isSpeaking: Boolean = false,
    val isExporting: Boolean = false,
    val message: String? = null,
    val exportedFile: String? = null
)

/**
 * Free, on-device text-to-speech powered by the Android TTS engine.
 * No API key, no network needed (offline voices work fully offline).
 */
class TextToSpeechViewModel(context: Context) : ViewModel() {

    private val appContext = context.applicationContext
    private val engine: TextToSpeech
    private val voiceMap = mutableMapOf<String, Voice>()
    private var exportTarget: File? = null

    private val _uiState = MutableStateFlow(TtsUiState())
    val uiState: StateFlow<TtsUiState> = _uiState.asStateFlow()

    init {
        engine = TextToSpeech(appContext) { status ->
            if (status == TextToSpeech.SUCCESS) {
                loadVoices()
            } else {
                _uiState.update {
                    it.copy(
                        isReady = false,
                        initError = "Text-to-speech is not available on this device. " +
                            "Install or enable a TTS engine in Android Settings → Accessibility → Text-to-speech output."
                    )
                }
            }
        }
        engine.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
            override fun onStart(utteranceId: String?) {
                _uiState.update { it.copy(isSpeaking = true) }
            }

            override fun onDone(utteranceId: String?) {
                _uiState.update { it.copy(isSpeaking = false) }
                if (utteranceId?.startsWith(EXPORT_PREFIX) == true) {
                    val file = exportTarget
                    _uiState.update {
                        it.copy(
                            isExporting = false,
                            exportedFile = file?.absolutePath,
                            message = if (file != null && file.length() > 0)
                                "Audio saved (${file.length() / 1024} KB)."
                            else
                                "Could not save audio — this voice may not support file export."
                        )
                    }
                    exportTarget = null
                }
            }

            @Deprecated("Deprecated in Java")
            override fun onError(utteranceId: String?) {
                _uiState.update {
                    it.copy(
                        isSpeaking = false,
                        isExporting = false,
                        message = "The voice engine could not play or save this text."
                    )
                }
            }
        })
    }

    private fun loadVoices() {
        val options: List<VoiceOption>
        try {
            val voices = engine.voices.orEmpty()
            voiceMap.clear()
            voices.forEach { v -> if (v.locale != null) voiceMap[v.name] = v }
            options = voiceMap.values
                .map { v ->
                    val locale = v.locale
                    val quality = when {
                        v.quality >= Voice.QUALITY_VERY_HIGH -> "Very high"
                        v.quality >= Voice.QUALITY_HIGH -> "High"
                        v.quality >= Voice.QUALITY_NORMAL -> "Normal"
                        else -> "Basic"
                    }
                    VoiceOption(
                        name = v.name,
                        label = locale.displayName.replaceFirstChar { it.uppercase() },
                        detail = buildString {
                            append(quality)
                            append(" quality")
                            if (v.isNetworkConnectionRequired) append(" · needs internet")
                            else append(" · offline")
                        },
                        requiresNetwork = v.isNetworkConnectionRequired
                    )
                }
                .sortedWith(
                    compareBy<VoiceOption> { it.requiresNetwork }
                        .thenBy { it.label }
                        .thenBy { it.name }
                )
        } catch (_: Throwable) {
            _uiState.update {
                it.copy(
                    isReady = false,
                    initError = "The voice engine did not report any voices. " +
                        "Enable a speech engine in Android Settings → Text-to-speech output."
                )
            }
            return
        }

        if (options.isEmpty()) {
            _uiState.update {
                it.copy(
                    isReady = false,
                    initError = "No voices installed. Download voice data in " +
                        "Android Settings → Accessibility → Text-to-speech output."
                )
            }
            return
        }

        val defaultName = try {
            engine.defaultVoice?.name?.takeIf { voiceMap.containsKey(it) }
        } catch (_: Throwable) {
            null
        }
        val selected = defaultName ?: options.first().name
        voiceMap[selected]?.let { v ->
            try {
                engine.voice = v
            } catch (_: Throwable) {
                // Some engines reject voice assignment; language fallback below.
            }
            try {
                engine.setLanguage(v.locale)
            } catch (_: Throwable) {
            }
        }
        _uiState.update {
            it.copy(isReady = true, voices = options, selectedVoice = selected, initError = null)
        }
    }

    fun onTextChange(value: String) {
        _uiState.update { it.copy(text = value.take(MAX_TEXT), message = null) }
    }

    fun onVoiceSelected(name: String) {
        val voice = voiceMap[name] ?: return
        try {
            engine.voice = voice
        } catch (_: Throwable) {
            _uiState.update { it.copy(message = "This voice could not be selected.") }
            return
        }
        _uiState.update { it.copy(selectedVoice = name) }
    }

    fun onRateChange(value: Float) {
        val clamped = value.coerceIn(0.5f, 2.0f)
        engine.setSpeechRate(clamped)
        _uiState.update { it.copy(rate = clamped) }
    }

    fun onPitchChange(value: Float) {
        val clamped = value.coerceIn(0.5f, 2.0f)
        engine.setPitch(clamped)
        _uiState.update { it.copy(pitch = clamped) }
    }

    fun speak() {
        val text = _uiState.value.text.trim()
        if (text.isEmpty()) {
            _uiState.update { it.copy(message = "Type or paste some text first.") }
            return
        }
        val params = Bundle()
        val result = engine.speak(text, TextToSpeech.QUEUE_FLUSH, params, "speak_${System.currentTimeMillis()}")
        if (result == TextToSpeech.ERROR) {
            _uiState.update { it.copy(message = "Could not start playback. Try another voice.") }
        } else {
            _uiState.update { it.copy(isSpeaking = true, message = null) }
        }
    }

    fun stop() {
        engine.stop()
        _uiState.update { it.copy(isSpeaking = false) }
    }

    /** Renders the current text to a WAV file in the app cache for sharing. */
    fun exportAudio() {
        val text = _uiState.value.text.trim()
        if (text.isEmpty()) {
            _uiState.update { it.copy(message = "Type or paste some text first.") }
            return
        }
        if (_uiState.value.isExporting) return
        _uiState.update { it.copy(isExporting = true, message = "Rendering audio…", exportedFile = null) }

        viewModelScope.launch {
            val file = withContext(Dispatchers.IO) {
                val dir = File(appContext.cacheDir, "tts").apply { mkdirs() }
                File(dir, "kuzmix-speech-${System.currentTimeMillis()}.wav")
            }
            exportTarget = file
            val result = engine.synthesizeToFile(
                text,
                Bundle(),
                file,
                EXPORT_PREFIX + System.currentTimeMillis()
            )
            if (result == TextToSpeech.ERROR) {
                exportTarget = null
                _uiState.update {
                    it.copy(
                        isExporting = false,
                        message = "This voice does not support saving audio. Pick an offline voice and try again."
                    )
                }
            }
        }
    }

    override fun onCleared() {
        engine.stop()
        engine.shutdown()
        super.onCleared()
    }

    private companion object {
        const val MAX_TEXT = 4000
        const val EXPORT_PREFIX = "export_"
    }
}
