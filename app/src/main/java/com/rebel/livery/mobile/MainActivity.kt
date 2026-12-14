package com.rebel.livery.mobile

import android.app.Activity
import android.app.ActivityManager
import android.app.AlertDialog
import android.content.Context
import android.content.Intent
import android.content.ClipData
import android.graphics.Color
import android.net.Uri
import android.os.Bundle
import android.os.PowerManager
import android.view.View
import android.view.WindowInsets
import android.webkit.*
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import android.widget.Toast
import androidx.core.content.FileProvider
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import org.json.JSONObject
import java.io.File
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Executors

internal data class Session(val url: String, val token: String)
internal object EngineHost {
    @Volatile private var session: Session? = null
    @Synchronized fun start(context: Context): Session {
        session?.let { return it }
        val web = File(context.filesDir, "web-0.9.0").apply { mkdirs() }
        listOf("index.html", "mobile.js", "mobile.css", "viewer.js", "camo-sample.js").forEach { name ->
            context.assets.open("web/$name").use { source -> File(web, name).outputStream().use { source.copyTo(it) } }
        }
        val m = memory(context)
        if (!Python.isStarted()) Python.start(AndroidPlatform(context.applicationContext))
        val result = Python.getInstance().getModule("mobile_server").callAttr("start", File(context.filesDir,"studio").absolutePath, web.absolutePath, m.getLong("totalMiB"), m.getLong("availableMiB"), m.getBoolean("lowRam"))
        val json = JSONObject(result.toString())
        return Session(json.getString("url"),json.getString("token")).also { session = it }
    }
    fun memory(context: Context): JSONObject {
        val am = context.getSystemService(Context.ACTIVITY_SERVICE) as ActivityManager
        val info = ActivityManager.MemoryInfo().also { am.getMemoryInfo(it) }
        return JSONObject().put("totalMiB",info.totalMem / 1048576).put("availableMiB",info.availMem / 1048576)
            .put("lowRam",am.isLowRamDevice).put("memoryClassMiB",am.memoryClass).put("device",android.os.Build.MODEL)
            .put("android",android.os.Build.VERSION.SDK_INT)
            .put("powerSave",(context.getSystemService(Context.POWER_SERVICE) as PowerManager).isPowerSaveMode)
    }
}

class MainActivity : Activity() {
    private val io = Executors.newSingleThreadExecutor()
    private lateinit var root: FrameLayout
    private var web: WebView? = null
    private var session: Session? = null
    private var picker: ValueCallback<Array<Uri>>? = null
    private var pendingFile: File? = null
    private var transferBusy = false
    private val pickRequest=1001
    private val saveRequest=1002
    private var pendingMime="application/octet-stream"
    private val maxTransfer=160L*1024*1024

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root=FrameLayout(this).apply { setBackgroundColor(Color.rgb(16,25,34)) }
        setContentView(root)
        // target 35 edge-to-edge: keep the WebView inside system bars and keyboard.
        root.setOnApplyWindowInsetsListener { v,insets ->
            if (android.os.Build.VERSION.SDK_INT>=30) {
                val b=insets.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout() or WindowInsets.Type.ime())
                v.setPadding(b.left,b.top,b.right,b.bottom)
            } else {
                @Suppress("DEPRECATION")
                v.setPadding(insets.systemWindowInsetLeft,insets.systemWindowInsetTop,insets.systemWindowInsetRight,insets.systemWindowInsetBottom)
            }
            insets
        }
        showLoading("Starting offline aircraft engine…")
        io.execute {
            try { val started=EngineHost.start(applicationContext); runOnUiThread { if(!isDestroyed) open(started) } }
            catch(e: Throwable) { runOnUiThread { if(!isDestroyed) showLoading("Unable to start local engine.\n${e.message ?: e.javaClass.simpleName}\nClose and restart the app.",false) } }
        }
    }
    private fun showLoading(message:String,progress:Boolean=true) {
        root.removeAllViews()
        val panel=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL; gravity=android.view.Gravity.CENTER; setPadding(32,32,32,32) }
        if(progress)panel.addView(ProgressBar(this))
        panel.addView(TextView(this).apply { text=message;textSize=17f;gravity=android.view.Gravity.CENTER;setTextColor(Color.WHITE) })
        root.addView(panel,FrameLayout.LayoutParams(-1,-1))
    }
    private fun sameOrigin(uri:Uri):Boolean {
        val base=Uri.parse(session?.url ?: return false)
        return uri.scheme=="http" && uri.host=="127.0.0.1" && uri.port==base.port && uri.userInfo==null
    }
    private fun open(s:Session) {
        session=s
        val w=WebView(this);web=w;root.removeAllViews();root.addView(w,FrameLayout.LayoutParams(-1,-1));w.setBackgroundColor(Color.rgb(16,25,34))
        w.settings.apply { javaScriptEnabled=true;domStorageEnabled=true;allowFileAccess=false;allowContentAccess=true;javaScriptCanOpenWindowsAutomatically=false;setSupportMultipleWindows(false);mixedContentMode=WebSettings.MIXED_CONTENT_NEVER_ALLOW;builtInZoomControls=false;displayZoomControls=false;setSupportZoom(false) }
        w.addJavascriptInterface(Bridge(),"RebelNative")
        w.webViewClient=object:WebViewClient() {
            override fun shouldOverrideUrlLoading(view:WebView,request:WebResourceRequest)=!sameOrigin(request.url)
            override fun shouldInterceptRequest(view:WebView,request:WebResourceRequest):WebResourceResponse? {
                val u=request.url
                if(sameOrigin(u)||u.scheme=="blob"||u.scheme=="data")return null
                return WebResourceResponse("text/plain","UTF-8",403,"Blocked",emptyMap(),"Offline mode".byteInputStream())
            }
            override fun onRenderProcessGone(view:WebView,detail:RenderProcessGoneDetail):Boolean {
                root.removeView(view);view.destroy();web=null
                showLoading("The 3D renderer stopped. Reopen the editor to recover your last committed project.",false)
                AlertDialog.Builder(this@MainActivity).setTitle("Renderer stopped").setMessage("Try Lite mode or a smaller aircraft after reopening.").setPositiveButton("Reopen"){_,_->open(s)}.setNegativeButton("Close"){_,_->finish()}.show();return true
            }
        }
        w.webChromeClient=object:WebChromeClient() {
            override fun onShowFileChooser(view:WebView,callback:ValueCallback<Array<Uri>>,params:FileChooserParams):Boolean {
                picker?.onReceiveValue(null);picker=callback
                val intent=Intent(Intent.ACTION_OPEN_DOCUMENT).apply { addCategory(Intent.CATEGORY_OPENABLE);type=when { params.acceptTypes.any { it == "image/jpeg" || it == "image/webp" } -> "image/*"; params.acceptTypes.any { it == "image/png" } -> "image/png"; else -> "*/*" };addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION) }
                try { startActivityForResult(intent,pickRequest) } catch(e:Exception) { picker?.onReceiveValue(null);picker=null;toast("No document picker available") }
                return true
            }
        }
        CookieManager.getInstance().setAcceptCookie(true)
        CookieManager.getInstance().setAcceptThirdPartyCookies(w,false)
        CookieManager.getInstance().setCookie(s.url,"rebel_session=${s.token}; Path=/; HttpOnly; SameSite=Strict") { accepted ->
            if(accepted&&!isDestroyed)w.loadUrl(s.url) else showLoading("Local session cookie could not be set.",false)
        }
    }
    private fun toast(message:String) { Toast.makeText(this,message,Toast.LENGTH_LONG).show() }
    private fun status(message:String,error:Boolean=false) { web?.evaluateJavascript("window.rebelNativeStatus?.(${JSONObject.quote(message)},$error)",null);if(error)toast(message) }
    inner class Bridge {
        @JavascriptInterface fun memory():String=EngineHost.memory(applicationContext).toString()
        @Suppress("DEPRECATION")
        @JavascriptInterface fun fullscreen(enabled:Boolean) {
            runOnUiThread { if(!isDestroyed) window.decorView.systemUiVisibility = if(enabled)
                View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY or View.SYSTEM_UI_FLAG_FULLSCREEN or View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                else 0 }
        }
        @JavascriptInterface fun transfer(kind:String,id:String,name:String,share:Boolean) {
            if(kind !in listOf("job","project","png","zip","collection","automotive") || !id.matches(Regex("[0-9a-f]{32}")))return
            val suffix=when(kind){"job"->".glb";"project"->".livery";"png"->".png";"collection"->".rebel-skins.json";"automotive"->".rebel-paints.json";else->".zip"}
            val safe=name.removeSuffix(suffix).replace(Regex("[^A-Za-z0-9 _.-]"),"_").trim('.',' ').take(90).ifEmpty { "aircraft" }+suffix
            runOnUiThread { if(!isDestroyed)prepareTransfer(kind,id,safe,share) }
        }
    }
    private fun prepareTransfer(kind:String,id:String,name:String,share:Boolean) {
        if(transferBusy){toast("Finish the current save first");return}
        val s=session ?: return;transferBusy=true;status("Preparing export…")
        val mime=when(kind){"job"->"model/gltf-binary";"project","collection","automotive"->"application/json";"png"->"image/png";else->"application/zip"}
        val route=if(kind=="png"||kind=="zip")"asset" else kind
        io.execute {
            var result:File?=null
            try {
                val dir=File(cacheDir,"shared").apply { mkdirs() };dir.listFiles()?.filter { System.currentTimeMillis()-it.lastModified()>86400000 }?.forEach { it.delete() }
                val file=File(dir,"${System.currentTimeMillis()}-$name");result=file
                val conn=URL(s.url+"api/download/$route/$id").openConnection() as HttpURLConnection
                conn.instanceFollowRedirects=false;conn.connectTimeout=10000;conn.readTimeout=60000;conn.setRequestProperty("Cookie","rebel_session=${s.token}")
                try { if(conn.responseCode!=200)throw IOException("Export unavailable (${conn.responseCode})")
                    if(conn.contentType?.substringBefore(';')!=mime)throw IOException("Unexpected export type")
                    conn.inputStream.use { source -> file.outputStream().use { dest -> val buffer=ByteArray(64*1024);var total=0L;while(true){val n=source.read(buffer);if(n<0)break;total+=n;if(total>maxTransfer)throw IOException("Export exceeds mobile file budget");dest.write(buffer,0,n)};if(total==0L)throw IOException("Empty export response") } }
                } finally { conn.disconnect() }
                runOnUiThread { if(isDestroyed){file.delete();return@runOnUiThread};try {
                    if(share){val uri=FileProvider.getUriForFile(this,"$packageName.files",file);val intent=Intent(Intent.ACTION_SEND).apply{type=mime;putExtra(Intent.EXTRA_STREAM,uri);clipData=ClipData.newRawUri(name,uri);addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)};startActivity(Intent.createChooser(intent,"Share aircraft"));transferBusy=false;status("Export prepared for sharing")}
                    else {pendingFile=file;pendingMime=mime;startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT).apply{addCategory(Intent.CATEGORY_OPENABLE);type=mime;putExtra(Intent.EXTRA_TITLE,name)},saveRequest)}
                }catch(e:Exception){file.delete();pendingFile=null;transferBusy=false;status(e.message?:"Unable to open save/share",true)} }
            }catch(e:Throwable){result?.delete();runOnUiThread{transferBusy=false;status(e.message?:"Export failed",true)}}
        }
    }
    @Deprecated("Activity result API used to avoid an extra dependency")
    override fun onActivityResult(requestCode:Int,resultCode:Int,data:Intent?) {
        super.onActivityResult(requestCode,resultCode,data)
        when(requestCode) {
            pickRequest->{val cb=picker;picker=null;cb?.onReceiveValue(if(resultCode==RESULT_OK&&data?.data!=null)arrayOf(data.data!!) else null)}
            saveRequest->{val file=pendingFile;pendingFile=null;val uri=data?.data
                if(file==null||resultCode!=RESULT_OK||uri==null){file?.delete();transferBusy=false;status("Save cancelled");return}
                io.execute { try{contentResolver.openOutputStream(uri,"w")?.use{dest->file.inputStream().use{it.copyTo(dest)}}?:throw IOException("Cannot open destination");runOnUiThread{status("Saved to selected location")}}catch(e:Exception){runOnUiThread{status(e.message?:"Save failed",true)}}finally{file.delete();runOnUiThread{transferBusy=false}} }
            }
        }
    }
    @Deprecated("Legacy back callback for API 24 compatibility")
    override fun onBackPressed() { val w=web;if(w==null){super.onBackPressed();return};w.evaluateJavascript("window.rebelBack?.() || false"){if(it!="true")AlertDialog.Builder(this).setTitle("Exit studio?").setMessage("Committed projects are recovered automatically. Unfinished exports may be lost if Android stops the process.").setPositiveButton("Exit"){_,_->finish()}.setNegativeButton("Stay",null).show()} }
    override fun onDestroy(){picker?.onReceiveValue(null);picker=null;web?.let{root.removeView(it);it.removeJavascriptInterface("RebelNative");it.destroy()};web=null;io.shutdown();super.onDestroy()}
}
