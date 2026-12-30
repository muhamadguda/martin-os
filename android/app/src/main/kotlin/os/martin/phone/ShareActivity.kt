package os.martin.phone

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.widget.Toast
import kotlinx.coroutines.launch

/** "Give to your PC" in the share sheet: shows nothing but the outcome. */
class ShareActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val text = intent.takeIf { it.action == Intent.ACTION_SEND }?.getStringExtra(Intent.EXTRA_TEXT)?.trim().orEmpty()
        val app = applicationContext
        if (text.isEmpty() || Martin.pc == null) {
            Toast.makeText(app, if (text.isEmpty()) "There is no text or link in this." else "Pair this phone with your PC first.", Toast.LENGTH_LONG).show()
        } else Martin.scope.launch {
            val done = Martin.give(text)
            Toast.makeText(app, if (done) "Your PC has it." else Martin.word.value, Toast.LENGTH_LONG).show()
        }
        finish()
    }
}
