package com.quanttum.downloader

import android.content.Context
import java.io.File

/** Keeps the download list on disk so it survives the app being closed. */
class Store(context: Context) {
    private val file = File(context.filesDir, "downloads.json")

    fun load(): List<Item> = runCatching { Item.listFromJson(file.readText()) }.getOrDefault(emptyList())

    fun save(items: List<Item>) {
        runCatching {
            val tmp = File(file.parentFile, "downloads.json.tmp")
            tmp.writeText(Item.listToJson(items))
            tmp.renameTo(file)
        }
    }
}
