package com.creaseglobal.cricket;
import android.app.Instrumentation;
import android.content.Intent;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.WebView;
import android.graphics.Bitmap;
import androidx.test.platform.app.InstrumentationRegistry;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.TimeUnit;
import java.io.File;
import java.io.FileOutputStream;
import org.junit.Test;
import static org.junit.Assert.*;

public class PlayTest {
    private static WebView view(View v) {
        if (v instanceof WebView) return (WebView) v;
        if(v instanceof ViewGroup) {
            ViewGroup g=(ViewGroup)v;
            for(int i=0;i<g.getChildCount();i++){
                WebView w=view(g.getChildAt(i));
                if(w!=null)return w;
            }
        }
        return null;
    }
    @Test public void loopbackScore() throws Exception {
        assertEquals("http://127.0.0.1:18786",BuildConfig.ORIGIN);
        Instrumentation ins=InstrumentationRegistry.getInstrumentation();
        Intent i=new Intent(ins.getTargetContext(),Centre.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        Centre a=(Centre) ins.startActivitySync(i);
        try {
            WebView w=view(a.getWindow().getDecorView());
            assertNotNull(w);
            String[] conditions={"!!document.querySelector('.hero')","!!document.querySelector('.total') && !document.querySelector('.runs') && document.documentElement.scrollWidth<=innerWidth"};
            for(int n=0;n<2;n++){
                String cond=conditions[n];
                String result="";
                for(int j=0;j<60;j++){
                    Thread.sleep(400);
                    ArrayBlockingQueue<String> answer=new ArrayBlockingQueue<>(1);
                    ins.runOnMainSync(()->w.evaluateJavascript(cond,answer::offer));
                    result=answer.poll(2,TimeUnit.SECONDS);
                    if("true".equals(result))break;
                }
                assertEquals(cond,"true",result);
                Bitmap shot=Bitmap.createBitmap(w.getWidth(),w.getHeight(),Bitmap.Config.ARGB_8888);
                ins.runOnMainSync(()->w.draw(new android.graphics.Canvas(shot)));
                File dest=new File(InstrumentationRegistry.getArguments().getString("additionalTestOutputDir",
                    ins.getTargetContext().getExternalFilesDir(null).getAbsolutePath()),"play"+n+".png");
                try(FileOutputStream f=new FileOutputStream(dest)){assertTrue(shot.compress(Bitmap.CompressFormat.PNG,100,f));}
                if(n==0)ins.runOnMainSync(()->w.evaluateJavascript("document.querySelector('.card').click()",null));
            }
        } finally {ins.runOnMainSync(a::finish);}
    }
}
