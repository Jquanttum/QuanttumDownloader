package com.quanttum.downloader

import java.util.Locale

object Util {
    private val urlRegex = Regex("""https?://[^\s<>"']+""")

    /** The first web link inside shared or pasted text, or null. */
    fun firstUrl(text: String?): String? =
        text?.let { urlRegex.find(it)?.value?.trimEnd('.', ',', ')', ']') }

    fun duration(seconds: Int): String {
        if (seconds <= 0) return ""
        val h = seconds / 3600; val m = seconds % 3600 / 60; val s = seconds % 60
        return if (h > 0) String.format(Locale.US, "%d:%02d:%02d", h, m, s) else String.format(Locale.US, "%d:%02d", m, s)
    }

    fun eta(seconds: Long): String = when {
        seconds <= 0 -> ""
        seconds < 60 -> "${seconds}s left"
        seconds < 3600 -> "${seconds / 60}m ${seconds % 60}s left"
        else -> "${seconds / 3600}h ${seconds % 3600 / 60}m left"
    }

    fun mime(name: String): String = when (name.substringAfterLast('.', "").lowercase()) {
        "mp4", "m4v" -> "video/mp4"
        "mkv" -> "video/x-matroska"
        "webm" -> "video/webm"
        "mp3" -> "audio/mpeg"
        "m4a" -> "audio/mp4"
        "opus", "ogg" -> "audio/ogg"
        else -> "application/octet-stream"
    }

    /** Turns yt-dlp's wall of text into one sentence a person can act on. */
    fun friendly(raw: String?): String {
        val t = (raw ?: "").trim()
        val low = t.lowercase()
        return when {
            "sign in to confirm" in low || "not a bot" in low ->
                "The site wants a sign-in or says this looks automated. Try 'Update yt-dlp' from the menu, then retry."
            "private video" in low -> "This video is private."
            "unsupported url" in low -> "That link isn't a video this app can download."
            "video unavailable" in low || "this video is not available" in low -> "This video isn't available (removed or region-locked)."
            "http error 403" in low || "http error 410" in low -> "The link expired or was refused. Tap Retry for a fresh one."
            "unable to resolve" in low || "urlopen error" in low || "timed out" in low || "network is unreachable" in low ->
                "No connection to the site. Check your internet and retry."
            "no space left" in low -> "The phone is out of storage."
            t.isEmpty() -> "Something went wrong."
            else -> t.lineSequence().lastOrNull { it.isNotBlank() }?.removePrefix("ERROR: ")?.take(220) ?: "Something went wrong."
        }
    }

    fun isExpiry(raw: String?): Boolean {
        val low = (raw ?: "").lowercase()
        return "http error 403" in low || "http error 410" in low || "expired" in low
    }
}
