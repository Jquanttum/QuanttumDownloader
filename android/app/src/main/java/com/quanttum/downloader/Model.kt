package com.quanttum.downloader

import org.json.JSONArray
import org.json.JSONObject

enum class State { QUEUED, RUNNING, PAUSED, DONE, FAILED, CANCELED }

/** What the person picked: video up to a height, or audio only. */
enum class Quality(val label: String, val audio: Boolean, val height: Int, val audioFormat: String = "") {
    BEST("Best video", false, 0),
    P1080("1080p", false, 1080),
    P720("720p", false, 720),
    P480("480p", false, 480),
    P360("360p", false, 360),
    MP3("MP3 audio", true, 0, "mp3"),
    M4A("M4A audio", true, 0, "m4a");

    companion object {
        fun from(name: String?) = entries.firstOrNull { it.name == name } ?: BEST
    }
}

/** One download. Immutable; the centre replaces it with a changed copy. */
data class Item(
    val id: String,
    val url: String,
    val title: String,
    val thumbnail: String?,
    val quality: Quality,
    val state: State = State.QUEUED,
    val progress: Float = 0f,
    val etaSeconds: Long = 0,
    val message: String = "",
    val outputUri: String? = null,
    val outputName: String? = null,
    val createdAt: Long = System.currentTimeMillis(),
) {
    val active get() = state == State.QUEUED || state == State.RUNNING

    fun toJson() = JSONObject().apply {
        put("id", id); put("url", url); put("title", title); put("thumbnail", thumbnail ?: JSONObject.NULL)
        put("quality", quality.name); put("state", state.name); put("progress", progress.toDouble())
        put("message", message); put("outputUri", outputUri ?: JSONObject.NULL)
        put("outputName", outputName ?: JSONObject.NULL); put("createdAt", createdAt)
    }

    companion object {
        fun fromJson(o: JSONObject) = Item(
            id = o.getString("id"),
            url = o.getString("url"),
            title = o.optString("title", "Video"),
            thumbnail = if (o.isNull("thumbnail")) null else o.optString("thumbnail"),
            quality = Quality.from(o.optString("quality")),
            state = runCatching { State.valueOf(o.optString("state")) }.getOrDefault(State.FAILED),
            progress = o.optDouble("progress", 0.0).toFloat(),
            message = o.optString("message", ""),
            outputUri = if (o.isNull("outputUri")) null else o.optString("outputUri"),
            outputName = if (o.isNull("outputName")) null else o.optString("outputName"),
            createdAt = o.optLong("createdAt", System.currentTimeMillis()),
        )

        fun listToJson(items: List<Item>) = JSONArray().also { a -> items.forEach { a.put(it.toJson()) } }.toString()

        fun listFromJson(text: String): List<Item> = runCatching {
            val a = JSONArray(text)
            (0 until a.length()).map { fromJson(a.getJSONObject(it)) }
        }.getOrDefault(emptyList())
    }
}

/** What "Analyse" found out about a link. */
data class Info(val url: String, val title: String, val thumbnail: String?, val uploader: String?, val seconds: Int)

sealed interface Engine {
    data object Loading : Engine
    data object Ready : Engine
    data class Broken(val reason: String) : Engine
}
