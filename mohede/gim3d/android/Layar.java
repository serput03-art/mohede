package id.mohede.pentas;

import android.app.Activity;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

/** Satu halaman lokal saja. Aplikasi tidak memerlukan server atau izin jaringan. */
public final class Layar extends Activity {
    private WebView gim;

    @Override public void onCreate(Bundle awal) {
        super.onCreate(awal);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        gim = new WebView(this);
        gim.setBackgroundColor(0xff071929);
        gim.setOverScrollMode(View.OVER_SCROLL_NEVER);
        gim.setVerticalScrollBarEnabled(false);
        gim.setHorizontalScrollBarEnabled(false);
        WebSettings aturan = gim.getSettings();
        aturan.setBlockNetworkLoads(true);
        aturan.setAllowContentAccess(false);
        aturan.setAllowFileAccess(false);
        aturan.setJavaScriptEnabled(true);
        aturan.setDomStorageEnabled(true);
        aturan.setMediaPlaybackRequiresUserGesture(false);
        aturan.setSupportZoom(false);
        aturan.setTextZoom(100);
        gim.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView tampilan, WebResourceRequest tautan) {
                return true;
            }
        });
        setContentView(gim);
        layarPenuh();
        // android_asset tetap dapat dibaca meski akses berkas pengguna dimatikan.
        gim.loadUrl("file:///android_asset/index.html");
    }

    @SuppressWarnings("deprecation")
    private void layarPenuh() {
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController kontrol = getWindow().getInsetsController();
            if (kontrol != null) {
                kontrol.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
                kontrol.hide(WindowInsets.Type.systemBars());
            }
        } else {
            getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_FULLSCREEN
                | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
        }
    }

    @Override public void onWindowFocusChanged(boolean fokus) {
        super.onWindowFocusChanged(fokus);
        if (fokus) layarPenuh();
    }

    @Override protected void onPause() {
        gim.onPause();
        super.onPause();
    }

    @Override protected void onResume() {
        super.onResume();
        gim.onResume();
    }

    @Override protected void onDestroy() {
        setContentView(new View(this));
        gim.destroy();
        super.onDestroy();
    }
}
