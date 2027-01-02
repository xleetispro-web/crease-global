package com.creaseglobal.cricket;

import android.app.Activity;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import java.io.ByteArrayInputStream;

/** A single customer origin. No JavaScript bridge, private host, intent URL or disk copy of a feed. */
public final class Centre extends Activity {
    private WebView page;
    private ProgressBar progress;
    private Button retry;
    private float startX, startY;
    private boolean pull, failed;
    private static final String ROOT = BuildConfig.ORIGIN + "/";

    private static boolean allowed(Uri uri) {
        return uri != null && uri.toString().startsWith(ROOT)
            && uri.getUserInfo() == null && uri.getEncodedAuthority().equals(Uri.parse(ROOT).getEncodedAuthority())
            && (uri.getScheme().equals("https") || BuildConfig.DEBUG && ROOT.equals("http://127.0.0.1:18786/"));
    }

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        FrameLayout frame = new FrameLayout(this);
        frame.setBackgroundColor(0xff050607);
        frame.setOnApplyWindowInsetsListener((v, insets) -> {
            v.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
            return insets.consumeSystemWindowInsets();
        });
        page = new WebView(this);
        frame.addView(page);
        progress = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        frame.addView(progress, new FrameLayout.LayoutParams(-1, -2, Gravity.TOP));
        retry = new Button(this);
        retry.setText("Match centre offline · Retry");
        retry.setVisibility(View.GONE);
        retry.setOnClickListener(v -> page.loadUrl(ROOT));
        frame.addView(retry, new FrameLayout.LayoutParams(-2, -2, Gravity.CENTER));
        setContentView(frame);

        page.setBackgroundColor(0xff050607);
        WebSettings settings = page.getSettings();
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setSafeBrowsingEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setJavaScriptEnabled(true);
        settings.setUserAgentString(settings.getUserAgentString() + " CreaseGlobal/" + BuildConfig.VERSION_NAME);
        CookieManager.getInstance().setAcceptThirdPartyCookies(page, false);
        page.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return !allowed(request.getUrl());
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                if (allowed(request.getUrl())) return null;
                return new WebResourceResponse("text/plain", "utf-8", new ByteArrayInputStream(new byte[0]));
            }
            @Override public void onPageStarted(WebView view, String url, android.graphics.Bitmap icon) {
                if (!allowed(Uri.parse(url))) { view.stopLoading(); offline(); return; }
                failed = false;
                progress.setVisibility(View.VISIBLE);
                retry.setVisibility(View.GONE);
                view.setVisibility(View.VISIBLE);
            }
            @Override public void onPageFinished(WebView view, String url) {
                progress.setVisibility(View.GONE);
                if (!failed && allowed(Uri.parse(url))) CookieManager.getInstance().flush();
            }
            @Override public void onReceivedError(WebView view, WebResourceRequest req, WebResourceError error) {
                if (req.isForMainFrame()) offline();
            }
            @Override public void onReceivedHttpError(WebView view, WebResourceRequest req, WebResourceResponse res) {
                if (req.isForMainFrame() && res.getStatusCode() >= 500) offline();
            }
        });
        page.setWebChromeClient(new WebChromeClient() {
            @Override public void onProgressChanged(WebView view, int n) { progress.setProgress(n); }
        });
        page.setOnTouchListener((v, e) -> {
            if (e.getActionMasked() == MotionEvent.ACTION_DOWN) {
                pull = !v.canScrollVertically(-1);
                startY = e.getY(); startX = e.getX();
            } else if (e.getActionMasked() == MotionEvent.ACTION_UP && pull) {
                float y = e.getY() - startY;
                Uri uri = Uri.parse(String.valueOf(page.getUrl()));
                if (allowed(uri) && ("/".equals(uri.getPath()) || uri.getPath().startsWith("/guest/match/") || "/play".equals(uri.getPath()) || uri.getPath().startsWith("/play/"))
                    && !v.canScrollVertically(-1) && y > 110 * getResources().getDisplayMetrics().density
                    && y > 2 * Math.abs(e.getX() - startX)) {
                    page.evaluateJavascript("document.dispatchEvent(new Event('crease-refresh'))", null);
                }
                pull = false;
            }
            return false;
        });
        if (Build.VERSION.SDK_INT >= 33)
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(0, this::back);
        page.loadUrl(ROOT);
    }

    private void offline() {
        failed = true;
        page.setVisibility(View.INVISIBLE);
        progress.setVisibility(View.GONE);
        retry.setVisibility(View.VISIBLE);
    }
    private void back() { if (page.canGoBack()) page.goBack(); else finish(); }
    @Override public void onBackPressed() { back(); }
    @Override protected void onPause() { page.onPause(); super.onPause(); }
    @Override protected void onResume() { super.onResume(); page.onResume(); }
    @Override protected void onDestroy() {
        ((ViewGroup)page.getParent()).removeView(page);
        page.destroy();
        super.onDestroy();
    }
}
