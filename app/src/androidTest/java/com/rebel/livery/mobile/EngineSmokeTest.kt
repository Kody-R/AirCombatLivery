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
        assertEquals(52,config.getJSONArray("patterns").length())
        assertEquals(50,config.getJSONObject("palettes").length())
        assertEquals(20,config.getJSONObject("signatures").length())
        val activity=instrumentation.startActivitySync(Intent(context,MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        try {
            val deadline=System.currentTimeMillis()+90000
            var ready=false
            while(System.currentTimeMillis()<deadline&&!ready){
                val latch=CountDownLatch(1)
                instrumentation.runOnMainSync {
                    fun locate(v:android.view.View):WebView? {if(v is WebView)return v;if(v is ViewGroup)for(i in 0 until v.childCount)locate(v.getChildAt(i))?.let{return it};return null}
                    val w=locate(activity.window.decorView)
                    if(w==null)latch.countDown()else w.evaluateJavascript("document.getElementById('status')?.textContent?.includes('Ready') || false"){ready=it=="true";latch.countDown()}
                }
                latch.await(3,TimeUnit.SECONDS);Thread.sleep(250)
            }
            assertTrue("WebView should load authenticated mobile workspace",ready)
        } finally { instrumentation.runOnMainSync {activity.finish()} }
    }
}
