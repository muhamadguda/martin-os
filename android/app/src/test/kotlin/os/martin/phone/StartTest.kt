package os.martin.phone

import android.app.NotificationManager
import android.content.Context
import android.content.Intent
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.shadows.ShadowToast

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [31, 35])
class StartTest {
    private val app: Context get() = RuntimeEnvironment.getApplication()

    @Test fun `opens unpaired and starts no service`() {
        Robolectric.buildActivity(MainActivity::class.java).setup()
        assertEquals(Here.Unpaired, Martin.here.value)
        assertEquals(null, shadowOf(RuntimeEnvironment.getApplication()).nextStartedService)
    }

    @Test fun `the service stands in front and stops without a PC`() {
        val s = Robolectric.buildService(Stay::class.java).create()
        assertNotNull(shadowOf(s.get()).lastForegroundNotification)
        s.startCommand(0, 1)
        assertTrue(shadowOf(s.get()).isStoppedBySelf)
        s.destroy()
        assertEquals(3, app.getSystemService(NotificationManager::class.java).notificationChannels.size)
    }

    @Test fun `a paired phone is remembered and the line begins`() {
        app.getSharedPreferences("martin", Context.MODE_PRIVATE).edit().putString("url", "https://127.0.0.1:9").putString("pin", "00".repeat(32)).putString("token", "t").commit()
        Martin.start(app)
        assertEquals(Here.Reaching, Martin.here.value)
        Boot().onReceive(app, Intent(Intent.ACTION_BOOT_COMPLETED))
        assertEquals(Stay::class.java.name, shadowOf(RuntimeEnvironment.getApplication()).nextStartedService.component!!.className)
        Martin.forget()
        assertEquals(Here.Unpaired, Martin.here.value)
    }

    @Test fun `sharing without a PC says what to do`() {
        Robolectric.buildActivity(ShareActivity::class.java, Intent(Intent.ACTION_SEND).putExtra(Intent.EXTRA_TEXT, "https://example.com")).create()
        assertEquals("Pair this phone with your PC first.", ShadowToast.getTextOfLatestToast())
    }
}
