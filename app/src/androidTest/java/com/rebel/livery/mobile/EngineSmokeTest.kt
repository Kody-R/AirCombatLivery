package com.rebel.livery.mobile

import android.app.Instrumentation
import android.content.Intent
import android.view.ViewGroup
import android.webkit.WebView
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

@RunWith(AndroidJUnit4::class)
class EngineSmokeTest {
    @Test fun authenticatedPythonAndWebView() {
        val instrumentation=InstrumentationRegistry.getInstrumentation()
        val context=instrumentation.targetContext
        val session=EngineHost.start(context)
        fun fetch(path:String,auth:Boolean):Pair<Int,String> {
            val c=URL(session.url+path).openConnection() as HttpURLConnection
            c.connectTimeout=10000;c.readTimeout=20000
            if(auth)c.setRequestProperty("Cookie","rebel_session=${session.token}")
            return try { val code=c.responseCode;code to (if(code==200)c.inputStream.bufferedReader().use{it.readText()}else "") } finally { c.disconnect() }
        }
        assertEquals(403,fetch("api/config",false).first)
        val config=JSONObject(fetch("api/config",true).second)
        assertEquals("0.9.0",config.getString("mobileVersion"))
        val library=JSONObject(fetch("api/library",true).second)
        assertTrue(library.getJSONObject("preferences").has("fps"))
        assertTrue(library.getJSONObject("preferences").has("environmentStrength"))
        assertTrue(library.getJSONObject("preferences").has("bloom"))
        assertEquals(68,config.getJSONArray("patterns").length())
        assertEquals(78,config.getJSONObject("palettes").length())
        assertEquals(50,config.getJSONObject("signatures").length())
        assertEquals(39,config.getJSONArray("markings").length())
        assertEquals(6,config.getJSONObject("wearPresets").length())
        assertEquals(7,config.getJSONArray("photoViews").length())
        assertEquals(5,config.getJSONArray("materialMaps").length())
        assertEquals(30,config.getJSONObject("effectPresets").length())
        assertEquals(100,config.getJSONObject("automotivePresets").length())
        assertEquals(16,config.getJSONObject("hybridPresets").length())
        assertEquals(13,config.getJSONArray("automotiveLayouts").length())
        assertEquals(11,config.getJSONArray("workshopReliefs").length())
        assertEquals(6,config.getJSONArray("workshopRarities").length())
        assertTrue(JSONObject(fetch("api/graphics/library",true).second).has("exports"))
        assertTrue(JSONObject(fetch("api/artwork",true).second).has("packages"))
        val preview=URL(session.url+"api/marking/preview").openConnection() as HttpURLConnection
        preview.connectTimeout=10000;preview.readTimeout=20000;preview.requestMethod="POST";preview.doOutput=true
        preview.setRequestProperty("Cookie","rebel_session=${session.token}");preview.setRequestProperty("Content-Type","application/json")
        try { preview.outputStream.use { it.write("{\"kind\":\"Custom text\",\"text\":\"RF\"}".toByteArray()) };assertEquals(200,preview.responseCode);assertEquals("image/png",preview.contentType);assertEquals(137,preview.inputStream.use{it.read()}) } finally { preview.disconnect() }
        val activity=instrumentation.startActivitySync(Intent(context,MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        try {
            val deadline=System.currentTimeMillis()+90000
            var ready=false
            while(System.currentTimeMillis()<deadline&&!ready){
                val latch=CountDownLatch(1)
                instrumentation.runOnMainSync {
                    fun locate(v:android.view.View):WebView? {if(v is WebView)return v;if(v is ViewGroup)for(i in 0 until v.childCount)locate(v.getChildAt(i))?.let{return it};return null}
                    val w=locate(activity.window.decorView)
                    if(w==null)latch.countDown()else w.evaluateJavascript("(/Ready|Recovered/.test(document.getElementById('status')?.textContent || ''))"){ready=it=="true";latch.countDown()}
                }
                latch.await(3,TimeUnit.SECONDS);Thread.sleep(250)
            }
            assertTrue("WebView should load authenticated mobile workspace",ready)
            val controls=CountDownLatch(1)
            var editorReady=false
            instrumentation.runOnMainSync {
                fun locate(v:android.view.View):WebView? {if(v is WebView)return v;if(v is ViewGroup)for(i in 0 until v.childCount)locate(v.getChildAt(i))?.let{return it};return null}
                locate(activity.window.decorView)?.evaluateJavascript("['layerDialog','draftAircraft','paletteGallery','savePrefs','undoBtn','markingStudio','weatherStudio','tapPlacement','markGallery','wearSliders','photoStudio','materialStudio','assetWizard','generateAsset','materialCommit','backgroundFile','effectsStudio','effectGallery','effectCommit','renderEnvironment','renderBloom','renderAnimate','photoStudioLighting','photoBloom','workshopPanel','wsMaskCanvas','wsGallery','renderAnimationMode','autoStudio','autoGallery','autoDraft','autoCommit','autoExport','hybridPanel','hybridPreset','hybridEnabled','hybridRelief','hybridEffect'].every(id=>!!document.getElementById(id))") { editorReady=it=="true";controls.countDown() } ?: controls.countDown()
            }
            assertTrue(controls.await(10,TimeUnit.SECONDS))
            assertTrue("Mobile editor controls should exist",editorReady)
        } finally { instrumentation.runOnMainSync {activity.finish()} }
    }
    @Test fun graphicsApiAndAssetDownloads() {
        val instrumentation=InstrumentationRegistry.getInstrumentation()
        val session=EngineHost.start(instrumentation.targetContext)
        fun req(path:String, body:ByteArray?=null, contentType:String="application/json"):ByteArray {
            val c=URL(session.url+path).openConnection() as HttpURLConnection
            c.connectTimeout=10000;c.readTimeout=60000;c.setRequestProperty("Cookie","rebel_session=${session.token}")
            if(body!=null){c.requestMethod="POST";c.doOutput=true;c.setRequestProperty("Content-Type",contentType);c.outputStream.use{it.write(body)}}
            return try { assertEquals(200,c.responseCode);c.inputStream.use{it.readBytes()} } finally { c.disconnect() }
        }
        fun jsonReq(path:String, data:JSONObject)=JSONObject(req(path,data.toString().toByteArray()).decodeToString())
        val raw=instrumentation.context.assets.open("graphics-fixture.glb").use{it.readBytes()}
        val imported=JSONObject(req("api/import",raw,"application/octet-stream").decodeToString())
        val sha=imported.getString("sha256")
        val layer=JSONObject("""{"sha256":"$sha","chosen":[[0,0]],"options":{"roughness":0.4,"metallic":0.2}}""")
        val edited=jsonReq("api/material/add",layer);assertTrue(edited.getJSONArray("layers").length()>0)
        val effect=jsonReq("api/effects/add",JSONObject("""{"sha256":"$sha","chosen":[[0,0]],"effect":{"preset":"Neon Circuit","workshop":{"relief":"Carbon fiber","rarity":"Epic","collection":"Test"}}}"""))
        assertTrue(effect.getJSONArray("layers").getJSONObject(effect.getJSONArray("layers").length()-1).has("specialEffect"))
        val sample=req("api/effects/preview", """{"effect":{"preset":"Mirror Gold"},"size":128,"shape":"sphere"}""".toByteArray())
        assertArrayEquals(byteArrayOf(137.toByte(),80,78,71),sample.copyOfRange(0,4))
        val paintSample=req("api/automotive/preview", """{"formula":{"preset":"Candy Apple Red"},"size":128}""".toByteArray())
        assertArrayEquals(byteArrayOf(137.toByte(),80,78,71),paintSample.copyOfRange(0,4))
        val painted=jsonReq("api/automotive/add",JSONObject("""{"sha256":"$sha","chosen":[[0,0]],"formula":{"preset":"Venom Shift","orangePeel":0.4}}"""))
        assertTrue(painted.getJSONArray("layers").getJSONObject(painted.getJSONArray("layers").length()-1).getJSONObject("specialEffect").has("automotive"))
        val photo=jsonReq("api/graphics/submit",JSONObject("""{"sha256":"$sha","kind":"photo","source":"current","size":256,"view":"top","studioLighting":true,"photoBloom":0.4}"""))
        val id=photo.getString("id");val deadline=System.currentTimeMillis()+120000
        var finished=false
        while(System.currentTimeMillis()<deadline&&!finished){
            val jobs=org.json.JSONArray(req("api/jobs").decodeToString())
            for(i in 0 until jobs.length()){val j=jobs.getJSONObject(i);if(j.getString("id")==id){val status=j.getString("state");assertFalse(j.optString("error"),status=="failed"||status=="cancelled");finished=status=="done"}}
            if(!finished)Thread.sleep(250)
        }
        assertTrue("Photo job completed",finished)
        val png=req("api/download/asset/$id");assertTrue(png.size>8);assertArrayEquals(byteArrayOf(137.toByte(),80,78,71),png.copyOfRange(0,4))
        assertArrayEquals(raw,req("api/source"))
        jsonReq("api/job/dismiss",JSONObject().put("id",id))
    }

}
