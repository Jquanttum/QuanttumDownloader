package com.quanttum.downloader

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

val Indigo = Color(0xFF312E81)
val Violet = Color(0xFF7C3AED)
val Cyan = Color(0xFF67E8F9)
val Ink = Color(0xFF12112B)
val CardBg = Color(0xFF1E1B4B)

private val scheme = darkColorScheme(
    primary = Cyan,
    onPrimary = Ink,
    secondary = Violet,
    background = Ink,
    onBackground = Color(0xFFEDEBFF),
    surface = CardBg,
    onSurface = Color(0xFFEDEBFF),
    surfaceVariant = Color(0xFF2A2766),
    onSurfaceVariant = Color(0xFFB9B5F0),
    error = Color(0xFFFF8A8A),
    outline = Color(0xFF5B57A8),
)

@Composable
fun QuanttumTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = scheme, content = content)
}
