package os.martin.phone

import org.json.JSONObject

data class Turn(val you: String, val martin: String = "")
data class Given(val id: String, val text: String, val link: Boolean)
data class Job(val title: String, val status: String, val here: Boolean = false)

/** What is known of the conversation. [take] is the only place that reads the PC's events. */
data class Talk(
    val state: String = "idle",
    val name: String = "MARTIN",
    val locked: Boolean = false,
    val doing: String = "",
    val turns: List<Turn> = emptyList(),
    val card: JSONObject? = null,
    val items: List<Given> = emptyList(),
    val jobs: List<Job> = emptyList(),
) {
    fun asked(text: String) = copy(turns = (turns + Turn(text)).takeLast(60), card = null)

    fun take(e: JSONObject): Talk = when (e.text("type")) {
        "state" -> {
            val now = e.text("state").ifEmpty { "idle" }
            val heard = e.text("heard").trim()
            val reply = e.text("reply").trim()
            val last = turns.lastOrNull()
            // The same words again are a new question only when he starts to think about them again.
            val fresh = heard.isNotEmpty() && (last == null || !last.you.equals(heard, true) || (state == "idle" && now == "thinking" && last.martin.isNotEmpty()))
            val all = when {
                fresh && last != null && last.martin == reply && now != "idle" -> turns + Turn(heard)   // still the answer before this one
                fresh -> turns + Turn(heard, reply)
                last != null && reply.isNotEmpty() && (heard.isNotEmpty() || last.martin.isNotEmpty()) -> turns.dropLast(1) + last.copy(martin = reply)
                else -> turns
            }
            copy(
                state = now, name = e.text("name").ifEmpty { name }, locked = e.optBoolean("locked"), doing = e.text("activity"),
                turns = all.takeLast(60), card = if (e.has("artifact")) e.optJSONObject("artifact") else if (fresh) null else card,
            )
        }
        "artifact" -> copy(card = e.optJSONObject("artifact"))
        "reply" -> turns.lastOrNull()?.let { copy(turns = turns.dropLast(1) + it.copy(martin = e.text("reply").trim())) } ?: this
        else -> this
    }

    fun handed(e: JSONObject) = copy(
        items = e.optJSONArray("items").objects().map { Given(it.text("id"), it.text("text"), it.optBoolean("link")) },
        jobs = e.optJSONArray("tasks").objects().map { Job(it.text("title"), it.text("status"), it.optBoolean("here")) },
    )
}
