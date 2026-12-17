package com.kuzmix.ai.domain.ai

import org.json.JSONObject
import java.io.BufferedReader
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.text.SimpleDateFormat
import java.util.Calendar
import java.util.Date
import java.util.Locale
import kotlin.math.pow

/** Runtime switch for optional online knowledge (Profile -> Online knowledge). */
object OnlineConfig {
    @Volatile
    var enabled: Boolean = true
}

/**
 * Fully offline assistant utilities: time/date, calculator, percentages,
 * linear equations, unit conversion and extractive summarisation.
 * Pure Kotlin — no network, no libraries.
 */
object QuickTools {

    private val mathCmd = Regex("^(what is|what's|whats|calculate|compute|evaluate|solve|find|work out)\\s+", RegexOption.IGNORE_CASE)
    private val equation = Regex("^(?:solve(?:\\s+for\\s+x)?\\s*[:\\-]?\\s*)?([+-]?\\d*\\.?\\d*)\\s*x\\s*(?:([+-]\\s*\\d+\\.?\\d*))?\\s*=\\s*([+-]?\\d+\\.?\\d*)$", RegexOption.IGNORE_CASE)
    private val percentOf = Regex("^(\\d+(?:\\.\\d+)?)\\s*(?:%|percent)\\s+of\\s+(\\d+(?:\\.\\d+)?)$", RegexOption.IGNORE_CASE)
    private val convertRe = Regex("^(?:convert\\s+)?([+-]?\\d+(?:\\.\\d+)?)\\s*([a-zA-Z°]+)\\s+(?:to|in|into)\\s+([a-zA-Z°]+)\\s*$", RegexOption.IGNORE_CASE)
    private val summarizeRe = Regex("^\\s*(summari[sz]e|tl;?dr|summary)\\b[:\\s-]*", RegexOption.IGNORE_CASE)
    private val timeRe = Regex("\\b(what time is it|what's the time|current time|time now|what time)\\b", RegexOption.IGNORE_CASE)
    private val dateRe = Regex("\\b(today's date|todays date|what is the date|what's the date|what day is (it|today))\\b", RegexOption.IGNORE_CASE)

    private val units = mapOf(
        "km" to ("length" to 1000.0), "kilometer" to ("length" to 1000.0), "kilometre" to ("length" to 1000.0),
        "m" to ("length" to 1.0), "meter" to ("length" to 1.0), "metre" to ("length" to 1.0),
        "cm" to ("length" to 0.01), "mm" to ("length" to 0.001),
        "mi" to ("length" to 1609.344), "mile" to ("length" to 1609.344), "miles" to ("length" to 1609.344),
        "ft" to ("length" to 0.3048), "foot" to ("length" to 0.3048), "feet" to ("length" to 0.3048),
        "in" to ("length" to 0.0254), "inch" to ("length" to 0.0254), "inches" to ("length" to 0.0254),
        "kg" to ("mass" to 1000.0), "kilogram" to ("mass" to 1000.0),
        "g" to ("mass" to 1.0), "gram" to ("mass" to 1.0), "mg" to ("mass" to 0.001),
        "lb" to ("mass" to 453.592), "lbs" to ("mass" to 453.592), "pound" to ("mass" to 453.592), "pounds" to ("mass" to 453.592),
        "oz" to ("mass" to 28.3495), "ounce" to ("mass" to 28.3495),
        "l" to ("volume" to 1.0), "liter" to ("volume" to 1.0), "litre" to ("volume" to 1.0),
        "ml" to ("volume" to 0.001), "gal" to ("volume" to 3.78541), "gallon" to ("volume" to 3.78541),
        "c" to ("temp" to 0.0), "celsius" to ("temp" to 0.0),
        "f" to ("temp" to 0.0), "fahrenheit" to ("temp" to 0.0), "k" to ("temp" to 0.0), "kelvin" to ("temp" to 0.0),
        "min" to ("time" to 60.0), "minute" to ("time" to 60.0), "minutes" to ("time" to 60.0),
        "h" to ("time" to 3600.0), "hr" to ("time" to 3600.0), "hour" to ("time" to 3600.0), "hours" to ("time" to 3600.0),
        "s" to ("time" to 1.0), "sec" to ("time" to 1.0), "second" to ("time" to 1.0), "seconds" to ("time" to 1.0),
        "day" to ("time" to 86400.0), "days" to ("time" to 86400.0)
    )

    private val stop = setOf(
        "a", "an", "the", "of", "in", "on", "to", "for", "and", "or", "is", "are", "was", "were", "be",
        "it", "its", "this", "that", "these", "those", "do", "does", "did", "can", "could", "will",
        "would", "should", "you", "your", "i", "me", "my", "we", "our", "they", "them", "he", "she",
        "his", "her", "with", "as", "at", "by", "from", "about", "into", "than", "then", "so", "if",
        "not", "no", "yes", "there", "here", "what", "which", "who", "how", "when", "where", "why",
        "have", "has", "had", "also", "just", "much", "many", "more", "most", "some", "any", "all"
    )

    private fun fmt(v: Double): String {
        return if (kotlin.math.abs(v - Math.round(v)) < 1e-9) {
            String.format(Locale.US, "%,d", Math.round(v))
        } else {
            String.format(Locale.US, "%.4f", v).trimEnd('0').trimEnd('.')
        }
    }

    fun answer(raw: String): String? {
        val text = raw.trim()
        if (timeRe.containsMatchIn(text)) {
            return "Current time: " + SimpleDateFormat("h:mm a", Locale.US).format(Date())
        }
        if (dateRe.containsMatchIn(text)) {
            return "Today's date: " + SimpleDateFormat("EEEE, d MMMM yyyy", Locale.US).format(Date())
        }

        // summariser
        summarizeRe.find(text)?.let { m ->
            val body = text.substring(m.range.last + 1).trim()
            if (body.length < 60) {
                return "Summarizer: paste the text after “Summarize:” — e.g. Summarize: <long text>"
            }
            return summarize(body)
        }

        val core = mathCmd.replace(text, "").lowercase(Locale.US).trim().trimEnd('?', '.')
        if (core.isEmpty()) return null

        equation.matchEntire(core)?.let { m ->
            val a = when (m.groupValues[1]) { "", "+" -> 1.0; "-" -> -1.0; else -> m.groupValues[1].toDoubleOrNull() ?: 1.0 }
            val b = m.groupValues[2].replace(" ", "").toDoubleOrNull() ?: 0.0
            val c = m.groupValues[3].toDoubleOrNull() ?: return null
            if (a == 0.0) return "Solve for x: this equation has no x term."
            return "Solve for x: x = " + fmt((c - b) / a)
        }
        percentOf.matchEntire(core)?.let { m ->
            val p = m.groupValues[1].toDouble()
            val n = m.groupValues[2].toDouble()
            return "Percentage: ${fmt(p)}% of ${fmt(n)} = ${fmt(p / 100.0 * n)}"
        }
        if (Regex("^[\\d\\s+\\-*/().^%]+$").matches(core) &&
            Regex("[\\d)]\\s*[+\\-*/^%]\\s*[\\d(]").containsMatchIn(core)
        ) {
            val compact = core.filter { !it.isWhitespace() }.replace("%", "/100")
            val v = Calculator(compact).parse()
            if (v != null) return "Calculator: $core = ${fmt(v)}"
        }
        return null
    }

    private fun summarize(text: String): String {
        val sentences = text.split(Regex("(?<=[.!?])\\s+|\\n+"))
            .map { it.trim() }.filter { it.length > 20 }
        if (sentences.size <= 2) return "Summary: " + text.take(600)
        val freq = HashMap<String, Int>()
        Regex("[a-z0-9]+").findAll(text.lowercase()).forEach { m ->
            val w = m.value
            if (w.length > 2 && w !in stop) freq[w] = (freq[w] ?: 0) + 1
        }
        val scored = sentences.mapIndexed { i, s ->
            val toks = Regex("[a-z0-9]+").findAll(s.lowercase()).map { it.value }
                .filter { it.length > 2 && it !in stop }.toList()
            var score = toks.sumOf { (freq[it] ?: 0).toDouble() } / kotlin.math.sqrt(toks.size.coerceAtLeast(1).toDouble())
            if (i == 0) score *= 1.25
            if (i == sentences.lastIndex) score *= 1.1
            Triple(score, i, s)
        }
        val take = kotlin.math.min(4, kotlin.math.max(1, sentences.size / 2))
        val top = scored.sortedByDescending { it.first }.take(take).sortedBy { it.second }
        return "Summary:\n" + top.joinToString("\n") { "• ${it.third}" }
    }

    /** Tiny recursive-descent calculator — no eval(). */
    private class Calculator(private val s: String) {
        private var i = 0
        fun parse(): Double? = try {
            val v = expr()
            if (i == s.length && v.isFinite()) v else null
        } catch (e: Exception) {
            null
        }

        private fun expr(): Double {
            var v = term()
            while (i < s.length) {
                when (s[i]) {
                    '+' -> { i++; v += term() }
                    '-' -> { i++; v -= term() }
                    else -> return v
                }
            }
            return v
        }

        private fun term(): Double {
            var v = power()
            while (i < s.length) {
                when (s[i]) {
                    '*' -> { i++; v *= power() }
                    '/' -> { i++; v /= power() }
                    else -> return v
                }
            }
            return v
        }

        private fun power(): Double {
            val base = unary()
            if (i < s.length && s[i] == '^') { i++; return base.pow(unary()) }
            return base
        }

        private fun unary(): Double {
            if (i < s.length && s[i] == '-') { i++; return -unary() }
            if (i < s.length && s[i] == '+') { i++; return unary() }
            return atom()
        }

        private fun atom(): Double {
            if (s[i] == '(') {
                i++
                val v = expr()
                if (s[i] != ')') throw IllegalArgumentException()
                i++
                return v
            }
            val start = i
            while (i < s.length && (s[i].isDigit() || s[i] == '.')) i++
            return s.substring(start, i).toDouble()
        }
    }
}

/**
 * Keyless online helpers: Wikipedia, Wikinews, Open-Meteo weather,
 * MyMemory translation, dictionaryapi.dev, DuckDuckGo Instant Answers.
 * Only called when OnlineConfig.enabled is true (or for "weather"/"translate"
 * requests, where it politely explains the toggle).
 */
object OnlineKnowledge {

    private const val UA = "KuzmixAI/2.0 (Android offline-first assistantrefresh)"

    private fun get(url: String, timeout: Int = 6000): String? {
        var conn: HttpURLConnection? = null
        return try {
            conn = (URL(url).openConnection() as HttpURLConnection).apply {
                connectTimeout = 5000
                readTimeout = timeout
                setRequestProperty("User-Agent", UA)
                setRequestProperty("Accept", "application/json, text/plain, */*")
            }
            if (conn.responseCode !in 200..299) return null
            BufferedReader(conn.inputStream.reader(Charsets.UTF_8)).use { r ->
                val sb = StringBuilder()
                var line = r.readLine()
                while (line != null && sb.length < 400_000) { sb.append(line); line = r.readLine() }
                sb.toString()
            }
        } catch (t: Throwable) {
            null
        } finally {
            try { conn?.disconnect() } catch (_: Throwable) {}
        }
    }

    private fun enc(s: String) = URLEncoder.encode(s, "UTF-8")
    private fun strip(s: String) = s.replace(Regex("<[^>]+>"), " ").replace("&quot;", "\"").replace("&#039;", "'")
        .replace("&amp;", "&").replace(Regex("\\s+"), " ").trim()

    private val weatherRe = Regex("\\b(weather|temperature|forecast|raining|rain|hot|cold)\\b.*\\b(in|at|for|of)\\s+([A-Za-z][A-Za-z .'\\-]{1,30})", RegexOption.IGNORE_CASE)
    private val filler = Regex("\\b(today|now|tomorrow|tonight|please|this week|currently|right now)\\b.*$", RegexOption.IGNORE_CASE)
    private val translate1 = Regex("^\\s*translate\\s+(?:this|it|the following)?\\s*(?:to|into|in)\\s+([A-Za-z]+)\\s*[:\\-]?\\s*(.*)$", setOf(RegexOption.IGNORE_CASE, RegexOption.DOT_MATCHES_ALL))
    private val translate2 = Regex("^\\s*translate\\s*[:\\-]?\\s*(.+?)\\s+(?:to|into)\\s+([A-Za-z]+)\\s*$", setOf(RegexOption.IGNORE_CASE, RegexOption.DOT_MATCHES_ALL))
    private val defineRe = Regex("^(?:what does|what is the meaning of|meaning of|define)\\s+(?:the word\\s+)?([a-z][a-z\\-']+)\\s*\\??$", RegexOption.IGNORE_CASE)
    private val newsRe = Regex("\\b(news|latest|current events?|happening|headlines?|breaking)\\b", RegexOption.IGNORE_CASE)

    private val cities = mapOf(
        "lagos" to (6.455 to 3.384), "abuja" to (9.076 to 7.399), "kano" to (12.0 to 8.52),
        "port harcourt" to (4.78 to 7.01), "ibadan" to (7.38 to 3.95), "benin city" to (6.34 to 5.62),
        "enugu" to (6.44 to 7.50), "kaduna" to (10.52 to 7.44), "london" to (51.51 to -0.13),
        "new york" to (40.71 to -74.01), "paris" to (48.86 to 2.35), "dubai" to (25.2 to 55.27),
        "johannesburg" to (-26.2 to 28.05), "accra" to (5.6 to -0.19), "nairobi" to (-1.29 to 36.82),
        "cairo" to (30.04 to 31.24), "tokyo" to (35.68 to 139.69), "delhi" to (28.61 to 77.21),
        "mumbai" to (19.08 to 72.88), "toronto" to (43.65 to -79.38), "sydney" to (-33.87 to 151.21)
    )
    private val weatherCodes = mapOf(
        0 to "clear sky", 1 to "mainly clear", 2 to "partly cloudy", 3 to "overcast", 45 to "fog", 48 to "freezing fog",
        51 to "light drizzle", 53 to "drizzle", 55 to "dense drizzle", 61 to "light rain", 63 to "rain", 65 to "heavy rain",
        71 to "light snow", 73 to "snow", 75 to "heavy snow", 80 to "rain showers", 81 to "rain showers",
        82 to "violent rain showers", 95 to "thunderstorm", 96 to "thunderstorm with hail", 99 to "thunderstorm with hail"
    )
    private val langs = mapOf(
        "english" to "en", "french" to "fr", "spanish" to "es", "german" to "de", "portuguese" to "pt",
        "italian" to "it", "arabic" to "ar", "chinese" to "zh-CN", "mandarin" to "zh-CN", "japanese" to "ja",
        "korean" to "ko", "russian" to "ru", "hindi" to "hi", "yoruba" to "yo", "igbo" to "ig",
        "hausa" to "ha", "swahili" to "sw", "turkish" to "tr", "dutch" to "nl"
    )

    /** Weather / translation — detected before the offline engine so it cannot hijack them. */
    fun utility(query: String): String? {
        val q = query.trim()
        if (!OnlineConfig.enabled) {
            if (weatherRe.containsMatchIn(q)) return "Weather needs the internet. Turn on Profile → Online knowledge and ask again."
            if (translate1.matches(q) || translate2.matches(q)) return "Translation uses a free online service. Turn on Profile → Online knowledge to use it."
            return null
        }
        weatherRe.find(q)?.let { m ->
            val city = filler.replace(m.groupValues[3], "").trim(' ', '?', '.', ',', ':', ';')
            if (city.isNotEmpty()) return weather(city)
        }
        translate1.matchEntire(q)?.let { m ->
            val lang = m.groupValues[1].trim()
            val body = m.groupValues[2].trim()
            if (lang.lowercase() in langs) {
                if (body.isEmpty()) return "What should I translate to ${lang.replaceFirstChar { it.uppercase() }}? Example: translate to French: Good morning"
                return translate(body, lang) ?: "I couldn't reach the translation service right now. Check your connection and try again."
            }
        }
        translate2.matchEntire(q)?.let { m ->
            val body = m.groupValues[1].trim()
            val lang = m.groupValues[2].trim()
            if (lang.lowercase() in langs) {
                return translate(body, lang) ?: "I couldn't reach the translation service right now. Check your connection and try again."
            }
        }
        return null
    }

    private fun weather(city: String): String {
        val key = city.lowercase().trim()
        val latlon = cities[key]
        if (latlon != null) {
            val data = get("https://api.open-meteo.com/v1/forecast?latitude=${latlon.first}&longitude=${latlon.second}" +
                "&current=temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m")
            if (data != null) {
                try {
                    val j = JSONObject(data).getJSONObject("current")
                    val desc = weatherCodes[j.optInt("weather_code", -1)] ?: "current conditions"
                    val name = key.split(" ").joinToString(" ") { it.replaceFirstChar { c -> c.uppercase() } }
                    return "Weather — $name: $desc, ${j.opt("temperature_2m")}°C (feels like ${j.opt("apparent_temperature")}°C), " +
                        "humidity ${j.opt("relative_humidity_2m")}%, wind ${j.opt("wind_speed_10m")} km/h.\n\n" +
                        "Source: Open-Meteo (open-meteo.com) — free, no API key"
                } catch (_: Throwable) {}
            }
        }
        return "I couldn't reach the weather service for $city right now. Check your connection or try a major city (Lagos, Abuja, London…)."
    }

    private fun translate(text: String, target: String): String? {
        val code = langs[target.lowercase()] ?: return null
        val data = get("https://api.mymemory.translated.net/get?q=${enc(text.take(4500))}&langpair=en|$code") ?: return null
        return try {
            val out = JSONObject(data).getJSONObject("responseData").optString("translatedText").trim()
            if (out.isEmpty() || out.uppercase().contains("MYMEMORY WARNING")) null
            else "Translated to ${target.replaceFirstChar { it.uppercase() }}: $out\n\nSource: MyMemory Translation (mymemory.translated.net)"
        } catch (_: Throwable) { null }
    }

    private fun dictionary(word: String): String? {
        val data = get("https://api.dictionaryapi.dev/api/v2/entries/en/${enc(word)}") ?: return null
        return try {
            val arr = org.json.JSONArray(data)
            val meanings = arr.getJSONObject(0).optJSONArray("meanings") ?: return null
            val lines = ArrayList<String>()
            for (i in 0 until kotlin.math.min(3, meanings.length())) {
                val m = meanings.getJSONObject(i)
                val def = m.optJSONArray("definitions")?.optJSONObject(0)?.optString("definition").orEmpty()
                if (def.isNotBlank()) lines.add("(${m.optString("partOfSpeech")}) $def")
            }
            if (lines.isEmpty()) null
            else "Meaning of “$word”:\n" + lines.joinToString("\n") + "\n\nSource: Free Dictionary API (dictionaryapi.dev)"
        } catch (_: Throwable) { null }
    }

    private fun wiki(query: String): String? {
        val search = get("https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch=${enc(query.take(200))}&srlimit=4&format=json&origin=*") ?: return null
        var title: String? = null
        try {
            val hits = JSONObject(search).getJSONObject("query").getJSONArray("search")
            val subj = query.lowercase().replaceFirstChar { it.uppercase() }
            var best = -1.0
            for (i in 0 until hits.length()) {
                val t = hits.getJSONObject(i).optString("title")
                var s = (4 - i) * 0.4
                if (t.equals(subj, ignoreCase = true)) s += 6.0
                if (t.lowercase() in subj.lowercase() || subj.lowercase() in t.lowercase()) s += 3.0
                s -= t.length * 0.01
                if (s > best) { best = s; title = t }
            }
        } catch (_: Throwable) {}
        title ?: return null
        val page = enc(title.replace(" ", "_"))
        val data = get("https://en.wikipedia.org/api/rest_v1/page/summary/$page") ?: return null
        return try {
            val j = JSONObject(data)
            val extract = j.optString("extract").trim()
            if (extract.length < 40) return null
            val desc = j.optString("description")
            val url = j.optJSONObject("content_urls")?.optJSONObject("desktop")?.optString("page")
                ?: "https://en.wikipedia.org/wiki/$page"
            val body = buildString {
                append(extract)
                if (desc.isNotBlank()) append("\n\n($desc)")
                append("\n\nSource: Wikipedia — $url\nLicence: CC BY-SA 4.0")
            }
            "${j.optString("title", title)}\n\n$body"
        } catch (_: Throwable) { null }
    }

    private fun news(query: String): String? {
        val data = get("https://en.wikinews.org/w/api.php?action=query&list=search&srsearch=${enc(query.take(120))}&srlimit=3&format=json&origin=*") ?: return null
        return try {
            val hits = JSONObject(data).getJSONObject("query").getJSONArray("search")
            if (hits.length() == 0) return null
            val sb = StringBuilder("Latest headlines (Wikinews):\n")
            for (i in 0 until hits.length()) {
                val h = hits.getJSONObject(i)
                val t = strip(h.optString("title"))
                val s = strip(h.optString("snippet"))
                sb.append("• ").append(t).append(" — ").append(s).append("\n  https://en.wikinews.org/wiki/")
                    .append(enc(t.replace(" ", "_"))).append("\n")
            }
            sb.append("\nSource: Wikinews — CC BY 2.5")
            sb.toString()
        } catch (_: Throwable) { null }
    }

    private fun ddg(query: String): String? {
        val data = get("https://api.duckduckgo.com/?format=json&no_html=1&no_redirect=1&skip_disambig=1&q=${enc(query.take(200))}") ?: return null
        return try {
            val j = JSONObject(data)
            var abstract = j.optString("AbstractText").trim()
            var url = j.optString("AbstractURL")
            val heading = j.optString("Heading").ifBlank { query }
            if (abstract.length < 40) {
                val topics = j.optJSONArray("RelatedTopics")
                if (topics != null) {
                    for (i in 0 until kotlin.math.min(4, topics.length())) {
                        val t = topics.optJSONObject(i)
                        val text = t?.optString("Text").orEmpty().trim()
                        if (text.length > 40) { abstract = text; url = t?.optString("FirstURL").orEmpty(); break }
                    }
                }
            }
            if (abstract.length < 40) null
            else buildString { append(abstract); if (url.isNotBlank()) append("\n\nSource: DuckDuckGo Instant Answer — $url") }
        } catch (_: Throwable) { null }
    }

    /** Called when the offline engine had no confident answer. */
    fun answer(query: String): String? {
        if (!OnlineConfig.enabled) return null
        val q = query.trim()
        if (q.isEmpty()) return null
        defineRe.matchEntire(q)?.let { m ->
            dictionary(m.groupValues[1])?.let { return it }
        }
        if (newsRe.containsMatchIn(q)) news(q)?.let { return it }
        wiki(q)?.let { return it }
        return ddg(q)
    }
}
