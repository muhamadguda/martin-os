package os.martin.phone

import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.net.URI
import java.net.URL
import java.security.MessageDigest
import java.security.cert.CertificateException
import java.security.cert.X509Certificate
import javax.net.ssl.HttpsURLConnection
import javax.net.ssl.SSLContext
import javax.net.ssl.X509TrustManager

/** The PC this phone belongs to. [pin] is the SHA-256 of its certificate, taken from the code on its screen. */
data class Pc(val url: String, val pin: String, val token: String)

/** What the code on the PC's screen says. */
data class Invitation(val url: String, val code: String, val pin: String) {
    companion object {
        fun read(text: String): Invitation? = runCatching {
            val u = URI(text.trim())
            val said = u.rawFragment.split("&").associate { it.substringBefore("=") to it.substringAfter("=", "") }
            val code = said["pair"].orEmpty()
            val pin = said["fp"].orEmpty().lowercase()
            if (u.scheme != "https" || u.host == null || !code.matches(Regex("[\\w-]{20,100}")) || !pin.matches(Regex("[0-9a-f]{64}"))) null
            else Invitation("https://${u.host}:${if (u.port > 0) u.port else 443}", code, pin)
        }.getOrNull()
    }
}

/** The PC answered, and the answer is no. */
class Refused(val code: Int, text: String) : IOException(text)

/** Something this app says itself. */
class Trouble(text: String) : IOException(text)

/** Trusts one certificate and no other: the PC made it itself, so no authority can vouch for it. */
class OnlyThisPc(private val pin: String) : X509TrustManager {
    override fun checkServerTrusted(chain: Array<X509Certificate>, how: String) {
        chain[0].checkValidity()
        val is_ = MessageDigest.getInstance("SHA-256").digest(chain[0].encoded).joinToString("") { "%02x".format(it) }
        if (is_ != pin) throw CertificateException("This isn't the PC you paired.")
    }

    override fun checkClientTrusted(chain: Array<X509Certificate>, how: String) = throw CertificateException()
    override fun getAcceptedIssuers() = emptyArray<X509Certificate>()
}

/** Talks to martin/remote.py. Every call waits for the network: never on the main thread. */
class Link(private val url: String, pin: String, private val token: String = "") {
    constructor(pc: Pc) : this(pc.url, pc.pin, pc.token)

    private val tls = SSLContext.getInstance("TLS").apply { init(null, arrayOf(OnlyThisPc(pin)), null) }.socketFactory

    private fun open(path: String, patience: Int = 15_000) = (URL(url + path).openConnection() as HttpsURLConnection).apply {
        sslSocketFactory = tls
        setHostnameVerifier { _, _ -> true } // the certificate itself is checked, which says more than the name in it
        connectTimeout = 6_000
        readTimeout = patience
        instanceFollowRedirects = false
        if (token.isNotEmpty()) setRequestProperty("Authorization", "Bearer $token")
    }

    private fun HttpsURLConnection.answered(): HttpsURLConnection {
        if (responseCode != 200) {
            val text = runCatching { JSONObject(errorStream.reader().readText()).getString("error") }.getOrDefault("Your PC answered with $responseCode.")
            throw Refused(responseCode, text)
        }
        return this
    }

    private fun post(path: String, body: JSONObject) = open(path).apply {
        requestMethod = "POST"
        doOutput = true
        setRequestProperty("Content-Type", "application/json")
        outputStream.use { it.write(body.toString().toByteArray()) }
    }.answered()

    /** The token that is this phone's key from now on. */
    fun pair(code: String, name: String): String {
        val c = post("/api/pair", JSONObject().put("code", code).put("name", name))
        return c.getHeaderField("Set-Cookie").orEmpty().substringAfter("martin_device=", "").substringBefore(";").ifEmpty { throw Trouble("Your PC sent no key.") }
    }

    fun command(cmd: String, vararg more: Pair<String, String>): JSONObject {
        val body = JSONObject().put("cmd", cmd)
        more.forEach { body.put(it.first, it.second) }
        return JSONObject(post("/api/command", body).inputStream.reader().readText())
    }

    fun status() = JSONObject(open("/api/status").answered().inputStream.reader().readText())

    fun image(path: String): ByteArray = open(path).answered().inputStream.use { it.readBytes() }

    /** One long line from the PC. [hold] gets the connection, to cut it from outside; [each] gets every event. */
    fun events(hold: (HttpsURLConnection) -> Unit, each: (JSONObject) -> Unit) {
        val c = open("/api/events?app=1", 75_000)
        hold(c)
        try {
            c.answered().inputStream.bufferedReader().forEachLine { if (it.isNotBlank()) each(JSONObject(it)) }
        } finally {
            c.disconnect()
        }
    }
}

fun JSONArray?.objects(): List<JSONObject> = if (this == null) emptyList() else (0 until length()).mapNotNull { optJSONObject(it) }
fun JSONArray?.texts(): List<String> = if (this == null) emptyList() else (0 until length()).map { if (isNull(it)) "" else opt(it).toString() }
fun JSONObject.text(key: String): String = if (isNull(key)) "" else optString(key)
