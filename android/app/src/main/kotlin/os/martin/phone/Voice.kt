package os.martin.phone

import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.speech.tts.TextToSpeech
import kotlinx.coroutines.flow.MutableStateFlow
import java.util.Locale

/** Hearing and speaking with what the phone has. Main thread only. */
object Voice {
    val hearing = MutableStateFlow(false)
    /** How loud it is, from 0 to 1. */
    val level = MutableStateFlow(0f)
    val words = MutableStateFlow("")
    private var ear: SpeechRecognizer? = null
    private var mouth: TextToSpeech? = null
    private var ready = false
    /** Asked by voice, so answered by voice. */
    private var spoken = false

    fun prepare(context: Context) {
        if (mouth == null) mouth = TextToSpeech(context.applicationContext) { ready = it == TextToSpeech.SUCCESS }
    }

    /** The phone understands speech by itself; otherwise its speech service may send the sound to its maker. */
    fun private(context: Context) = SpeechRecognizer.isOnDeviceRecognitionAvailable(context)
    fun possible(context: Context) = private(context) || SpeechRecognizer.isRecognitionAvailable(context)

    fun listen(context: Context, onPhone: Boolean = private(context)) {
        hush()
        ear?.destroy()
        words.value = ""
        hearing.value = true
        ear = (if (onPhone) SpeechRecognizer.createOnDeviceSpeechRecognizer(context) else SpeechRecognizer.createSpeechRecognizer(context)).apply {
            setRecognitionListener(object : RecognitionListener {
                override fun onRmsChanged(db: Float) { level.value = ((db + 2f) / 12f).coerceIn(0f, 1f) }
                override fun onPartialResults(some: Bundle) { best(some)?.let { words.value = it } }
                override fun onResults(all: Bundle) {
                    val said = best(all) ?: words.value
                    done()
                    if (said.isBlank()) Martin.word.value = "I didn't hear anything." else { spoken = true; Martin.ask(said) }
                }
                override fun onError(error: Int) {
                    done()
                    Martin.word.value = when (error) {
                        SpeechRecognizer.ERROR_NO_MATCH, SpeechRecognizer.ERROR_SPEECH_TIMEOUT -> "I didn't hear anything."
                        SpeechRecognizer.ERROR_LANGUAGE_NOT_SUPPORTED, SpeechRecognizer.ERROR_LANGUAGE_UNAVAILABLE ->
                            "Your phone's speech recognition lacks this language. It can be added in the phone's settings, under voice input."
                        SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS -> "MARTIN may not use the microphone. You can allow it in the phone's settings."
                        SpeechRecognizer.ERROR_CLIENT -> ""
                        else -> "The phone's speech recognition didn't answer. Try again, or type."
                    }
                }
                override fun onReadyForSpeech(p: Bundle?) {}
                override fun onBeginningOfSpeech() {}
                override fun onBufferReceived(b: ByteArray?) {}
                override fun onEndOfSpeech() { level.value = 0f }
                override fun onEvent(type: Int, p: Bundle?) {}
            })
            startListening(
                Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                    .putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true),
            )
        }
    }

    private fun best(b: Bundle) = b.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull()?.takeIf { it.isNotBlank() }
    private fun done() { hearing.value = false; level.value = 0f; words.value = "" }

    /** Enough said: what was heard goes to MARTIN. */
    fun enough() { ear?.stopListening() }
    fun cancel() { ear?.cancel(); done() }

    fun answer(text: String) {
        if ((spoken || Martin.aloud.value) && ready) {
            val arabic = text.count { it in '\u0600'..'\u06FF' } > text.length / 4
            mouth?.language = if (arabic) Locale.forLanguageTag("ar") else Locale.getDefault().let { if (it.language == "ar") Locale.US else it }
            text.chunked(TextToSpeech.getMaxSpeechInputLength() - 1).forEach { mouth?.speak(it, TextToSpeech.QUEUE_ADD, null, "martin") }
        }
        spoken = false
    }

    fun hush() { mouth?.stop() }
}
