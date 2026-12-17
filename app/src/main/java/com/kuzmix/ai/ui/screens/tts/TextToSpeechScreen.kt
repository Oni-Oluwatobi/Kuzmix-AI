package com.kuzmix.ai.ui.screens.tts

import android.content.Intent
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material.icons.filled.Stop
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.core.content.FileProvider
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.kuzmix.ai.ui.components.KuzmixButton
import com.kuzmix.ai.ui.components.KuzmixButtonStyle
import com.kuzmix.ai.ui.theme.KuzmixBackground
import com.kuzmix.ai.ui.theme.KuzmixBorder
import com.kuzmix.ai.ui.theme.KuzmixOrange
import com.kuzmix.ai.ui.theme.KuzmixOrangeContainer
import com.kuzmix.ai.ui.theme.KuzmixRadius
import com.kuzmix.ai.ui.theme.KuzmixSpacing
import com.kuzmix.ai.ui.theme.KuzmixSurface
import com.kuzmix.ai.ui.theme.KuzmixSurfaceElevated
import com.kuzmix.ai.ui.theme.KuzmixTextPrimary
import com.kuzmix.ai.ui.theme.KuzmixTextSecondary
import com.kuzmix.ai.ui.theme.KuzmixTextTertiary
import java.io.File

@Composable
fun TextToSpeechScreen(
    viewModel: TextToSpeechViewModel,
    onBack: () -> Unit
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    val context = LocalContext.current
    var showVoices by remember { mutableStateOf(false) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(KuzmixBackground)
    ) {
        // Top bar
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 8.dp, vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            IconButton(onClick = onBack) {
                Icon(
                    Icons.AutoMirrored.Filled.ArrowBack,
                    contentDescription = "Back",
                    tint = KuzmixTextPrimary
                )
            }
            Text(
                text = "Text to Speech",
                style = MaterialTheme.typography.titleLarge,
                color = KuzmixTextPrimary,
                fontWeight = FontWeight.SemiBold
            )
        }

        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = KuzmixSpacing.ScreenHorizontal)
                .padding(bottom = KuzmixSpacing.Huge)
        ) {
            Text(
                text = "Turn any text into speech with your device's voices — free and offline.",
                style = MaterialTheme.typography.bodySmall,
                color = KuzmixTextSecondary
            )

            Spacer(modifier = Modifier.height(KuzmixSpacing.Lg))

            when {
                state.initError != null -> {
                    Box(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(KuzmixRadius.Card))
                            .background(KuzmixSurface)
                            .padding(KuzmixSpacing.Lg)
                    ) {
                        Text(
                            text = state.initError!!,
                            style = MaterialTheme.typography.bodyMedium,
                            color = KuzmixTextSecondary
                        )
                    }
                    return@Column
                }
                !state.isReady -> {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(vertical = KuzmixSpacing.Xl),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.Center
                    ) {
                        CircularProgressIndicator(modifier = Modifier.size(18.dp), color = KuzmixOrange, strokeWidth = 2.dp)
                        Spacer(modifier = Modifier.width(KuzmixSpacing.Sm))
                        Text(
                            text = "Loading voices…",
                            style = MaterialTheme.typography.bodySmall,
                            color = KuzmixTextSecondary
                        )
                    }
                    return@Column
                }
            }

            OutlinedTextField(
                value = state.text,
                onValueChange = viewModel::onTextChange,
                modifier = Modifier.fillMaxWidth(),
                placeholder = { Text("Paste or type the text to read aloud…", color = KuzmixTextTertiary) },
                minLines = 5,
                maxLines = 10,
                colors = OutlinedTextFieldDefaults.colors(
                    focusedContainerColor = KuzmixSurfaceElevated,
                    unfocusedContainerColor = KuzmixSurfaceElevated,
                    focusedBorderColor = KuzmixBorder,
                    unfocusedBorderColor = KuzmixBorder,
                    focusedTextColor = KuzmixTextPrimary,
                    unfocusedTextColor = KuzmixTextPrimary,
                    cursorColor = KuzmixOrange
                ),
                shape = RoundedCornerShape(KuzmixRadius.Medium)
            )
            Text(
                text = "${state.text.length} / 4000 characters",
                style = MaterialTheme.typography.labelSmall,
                color = KuzmixTextTertiary,
                modifier = Modifier.padding(top = KuzmixSpacing.Xs)
            )

            Spacer(modifier = Modifier.height(KuzmixSpacing.Xl))

            // Voice picker
            Text(
                text = "Voice",
                style = MaterialTheme.typography.titleSmall,
                color = KuzmixTextPrimary,
                fontWeight = FontWeight.SemiBold
            )
            Spacer(modifier = Modifier.height(KuzmixSpacing.Sm))
            val selected = state.voices.firstOrNull { it.name == state.selectedVoice }
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(KuzmixRadius.Card))
                    .background(KuzmixSurface)
                    .border(1.dp, KuzmixBorder, RoundedCornerShape(KuzmixRadius.Card))
                    .clickable { showVoices = true }
                    .padding(KuzmixSpacing.Lg),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Box(
                    modifier = Modifier
                        .size(40.dp)
                        .clip(RoundedCornerShape(KuzmixRadius.Small))
                        .background(KuzmixOrangeContainer),
                    contentAlignment = Alignment.Center
                ) {
                    Text(
                        text = "TTS",
                        style = MaterialTheme.typography.labelSmall,
                        color = KuzmixOrange,
                        fontWeight = FontWeight.Bold
                    )
                }
                Spacer(modifier = Modifier.width(KuzmixSpacing.Lg))
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = selected?.label ?: "System default voice",
                        style = MaterialTheme.typography.bodyLarge,
                        color = KuzmixTextPrimary,
                        fontWeight = FontWeight.SemiBold,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                    Text(
                        text = selected?.detail ?: "${state.voices.size} voices available",
                        style = MaterialTheme.typography.labelSmall,
                        color = KuzmixTextSecondary
                    )
                }
                Text(
                    text = "Change",
                    style = MaterialTheme.typography.labelLarge,
                    color = KuzmixOrange,
                    fontWeight = FontWeight.SemiBold
                )
            }

            Spacer(modifier = Modifier.height(KuzmixSpacing.Xl))

            SliderRow(
                label = "Speed",
                value = state.rate,
                valueText = String.format("%.2fx", state.rate),
                onChange = viewModel::onRateChange
            )

            Spacer(modifier = Modifier.height(KuzmixSpacing.Md))

            SliderRow(
                label = "Pitch",
                value = state.pitch,
                valueText = String.format("%.2fx", state.pitch),
                onChange = viewModel::onPitchChange
            )

            Spacer(modifier = Modifier.height(KuzmixSpacing.Xl))

            if (state.message != null) {
                Text(
                    text = state.message!!,
                    style = MaterialTheme.typography.bodySmall,
                    color = KuzmixTextSecondary,
                    modifier = Modifier.padding(bottom = KuzmixSpacing.Md)
                )
            }

            if (state.isSpeaking) {
                KuzmixButton(
                    text = "Stop speaking",
                    onClick = viewModel::stop,
                    leadingIcon = Icons.Filled.Stop,
                    style = KuzmixButtonStyle.Outline
                )
            } else {
                KuzmixButton(
                    text = "Speak",
                    onClick = viewModel::speak,
                    enabled = state.text.isNotBlank(),
                    leadingIcon = Icons.Filled.PlayArrow
                )
            }

            Spacer(modifier = Modifier.height(KuzmixSpacing.Md))

            KuzmixButton(
                text = if (state.isExporting) "Rendering audio…" else "Save as audio file",
                onClick = viewModel::exportAudio,
                enabled = state.text.isNotBlank() && !state.isExporting,
                loading = state.isExporting,
                style = KuzmixButtonStyle.Secondary
            )

            if (state.exportedFile != null) {
                Spacer(modifier = Modifier.height(KuzmixSpacing.Sm))
                TextButton(
                    onClick = {
                        val file = File(state.exportedFile!!)
                        if (file.exists()) {
                            val uri = FileProvider.getUriForFile(
                                context,
                                "${context.packageName}.fileprovider",
                                file
                            )
                            val share = Intent(Intent.ACTION_SEND).apply {
                                type = "audio/wav"
                                putExtra(Intent.EXTRA_STREAM, uri)
                                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                            }
                            context.startActivity(Intent.createChooser(share, "Share audio"))
                        }
                    },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("Share saved audio", color = KuzmixOrange)
                }
            }
        }
    }

    if (showVoices) {
        VoicePickerDialog(
            voices = state.voices,
            selectedName = state.selectedVoice,
            onSelect = {
                viewModel.onVoiceSelected(it)
                showVoices = false
            },
            onDismiss = { showVoices = false }
        )
    }
}

@Composable
private fun SliderRow(
    label: String,
    value: Float,
    valueText: String,
    onChange: (Float) -> Unit
) {
    Column {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween
        ) {
            Text(
                text = label,
                style = MaterialTheme.typography.titleSmall,
                color = KuzmixTextPrimary,
                fontWeight = FontWeight.SemiBold
            )
            Text(
                text = valueText,
                style = MaterialTheme.typography.labelMedium,
                color = KuzmixTextSecondary
            )
        }
        Slider(
            value = value,
            onValueChange = onChange,
            valueRange = 0.5f..2.0f,
            colors = SliderDefaults.colors(
                thumbColor = KuzmixOrange,
                activeTrackColor = KuzmixOrange,
                inactiveTrackColor = KuzmixBorder
            )
        )
    }
}

@Composable
private fun VoicePickerDialog(
    voices: List<VoiceOption>,
    selectedName: String?,
    onSelect: (String) -> Unit,
    onDismiss: () -> Unit
) {
    AlertDialog(
        onDismissRequest = onDismiss,
        containerColor = KuzmixSurface,
        title = {
            Text(
                text = "Choose a voice",
                style = MaterialTheme.typography.titleMedium,
                color = KuzmixTextPrimary,
                fontWeight = FontWeight.SemiBold
            )
        },
        text = {
            LazyColumn(modifier = Modifier.heightIn(max = 400.dp)) {
                items(voices, key = { it.name }) { voice ->
                    val isSelected = voice.name == selectedName
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(KuzmixRadius.Small))
                            .background(if (isSelected) KuzmixOrangeContainer else KuzmixSurface)
                            .clickable { onSelect(voice.name) }
                            .padding(vertical = KuzmixSpacing.Md, horizontal = KuzmixSpacing.Sm),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text(
                                text = voice.label,
                                style = MaterialTheme.typography.bodyMedium,
                                color = if (isSelected) KuzmixOrange else KuzmixTextPrimary,
                                fontWeight = if (isSelected) FontWeight.SemiBold else FontWeight.Normal,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis
                            )
                            Text(
                                text = voice.detail,
                                style = MaterialTheme.typography.labelSmall,
                                color = KuzmixTextSecondary
                            )
                        }
                        if (isSelected) {
                            Text(
                                text = "Selected",
                                style = MaterialTheme.typography.labelSmall,
                                color = KuzmixOrange
                            )
                        }
                    }
                }
            }
        },
        confirmButton = {
            TextButton(onClick = onDismiss) {
                Text("Close", color = KuzmixOrange)
            }
        }
    )
}
