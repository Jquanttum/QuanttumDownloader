package com.quanttum.downloader

/** One video inside a playlist, as listed (no thumbnail or length yet). */
data class Entry(val url: String, val title: String)

/** What "Check link" found: one video, or a playlist/channel of several. */
sealed interface Found {
    data class Single(val info: Info) : Found
    data class Playlist(val url: String, val entries: List<Entry>) : Found
}
