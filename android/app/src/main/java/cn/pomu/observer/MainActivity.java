package cn.pomu.observer;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.graphics.Color;
import android.net.Uri;
import android.net.VpnService;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.util.Base64;
import android.view.View;
import android.view.Window;
import android.webkit.CookieManager;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.TextView;
import android.widget.Toast;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class MainActivity extends Activity {
    private static final String TAG = "PomuObserver";
    private static final int REQUEST_OPEN_FILE = 1001;
    private static final int REQUEST_SAVE_EXPORT = 1002;
    private static final int REQUEST_VPN_CONSENT = 1003;
    private static final int REQUEST_CAPTURE_NOTIFICATIONS = 1004;
    private static final long MAX_EXPORT_BYTES = 64L * 1024 * 1024;
    private static final int MAX_ANALYSIS_IMAGE_BYTES = 32 * 1024 * 1024;
    private static final int MAX_ANALYSIS_BASE64_CHARS = ((MAX_ANALYSIS_IMAGE_BYTES + 2) / 3) * 4 + 1024;
    private static final String[] SILVER_PALACE_PACKAGES = {
            "com.happyelements.silverpalace",
            "com.elementagames.silverpalace.google"
    };

    private WebView webView;
    private View loadingPanel;
    private View loadingProgress;
    private TextView loadingText;
    private ValueCallback<Uri[]> filePathCallback;
    private final AtomicBoolean exportInFlight = new AtomicBoolean(false);
    private volatile String apiBase;
    private volatile String sessionCookie;
    private volatile int serverPort = -1;
    private boolean mainFrameFailed;

    private byte[] pendingExport;
    private String pendingExportMime = "application/octet-stream";
    private String pendingExportName = "pomu-observer.csv";
    private boolean pendingExportIsImage = false;
    private String pendingCapturePackage;
    private String pendingCaptureLabel;
    private final Handler clipboardHandler = new Handler(Looper.getMainLooper());

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        Window window = getWindow();
        window.setStatusBarColor(Color.parseColor("#14100B"));
        window.setNavigationBarColor(Color.parseColor("#14100B"));
        setContentView(R.layout.activity_main);

        webView = findViewById(R.id.web_view);
        loadingPanel = findViewById(R.id.loading_panel);
        loadingProgress = findViewById(R.id.loading_progress);
        loadingText = findViewById(R.id.loading_text);

        configureWebView();
        startMobileServer();
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (CaptureState.isActive()) {
            scheduleClipboardCheck();
        }
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus && CaptureState.isActive()) {
            scheduleClipboardCheck();
        }
    }

    private void scheduleClipboardCheck() {
        clipboardHandler.removeCallbacksAndMessages(null);
        clipboardHandler.postDelayed(() -> {
            if (!isFinishing() && !isDestroyed() && CaptureState.isActive()) {
                offerCapturedClipboard();
            }
        }, 350);
    }

    private String readClipboardText() {
        try {
            ClipboardManager clipboard =
                    (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (clipboard == null || !clipboard.hasPrimaryClip()) {
                return null;
            }
            ClipData clip = clipboard.getPrimaryClip();
            if (clip == null || clip.getItemCount() == 0) {
                return null;
            }
            CharSequence chars = clip.getItemAt(0).coerceToText(this);
            return chars == null ? "" : chars.toString();
        } catch (Exception error) {
            // Android 10+ 可能在个别厂商系统上限制后台读取剪贴板；此时仍可手动粘贴。
            Log.w(TAG, "未能读取自动捕获所需的剪贴板文字");
            return null;
        }
    }

    private void offerCapturedClipboard() {
        String text = readClipboardText();
        if (text != null) {
            if (text.isEmpty() || text.length() > 32000
                    || !text.contains("pd-release-cn-gacha.happyelement.com.cn")) {
                return;
            }
            CaptureState.offerPending(text);
        }
    }

    private void configureWebView() {
        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(true);
        settings.setAllowFileAccessFromFileURLs(false);
        settings.setAllowUniversalAccessFromFileURLs(false);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);
        settings.setSupportMultipleWindows(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setMediaPlaybackRequiresUserGesture(true);
        settings.setGeolocationEnabled(false);
        settings.setSupportZoom(false);
        settings.setBuiltInZoomControls(false);
        settings.setDisplayZoomControls(false);
        settings.setCacheMode(WebSettings.LOAD_DEFAULT);
        webView.setBackgroundColor(Color.parseColor("#100C08"));
        webView.setOverScrollMode(View.OVER_SCROLL_NEVER);
        webView.setVerticalScrollBarEnabled(true);
        CookieManager.getInstance().setAcceptCookie(true);
        webView.addJavascriptInterface(new ExportBridge(), "PomuNative");

        if ((getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0) {
            WebView.setWebContentsDebuggingEnabled(true);
        }

        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                if (uri == null) {
                    return true;
                }
                if (isAllowedAppUri(uri)) {
                    return false;
                }
                String scheme = uri.getScheme();
                if ("about".equalsIgnoreCase(scheme) && "blank".equals(uri.getSchemeSpecificPart())) {
                    return false;
                }
                if ("http".equalsIgnoreCase(scheme) || "https".equalsIgnoreCase(scheme)) {
                    openInExternalBrowser(uri);
                }
                return true;
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                if (mainFrameFailed || url == null || !isAllowedAppUri(Uri.parse(url))) {
                    return;
                }
                loadingPanel.setVisibility(View.GONE);
                webView.setVisibility(View.VISIBLE);
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                if (request.isForMainFrame()) {
                    showStartupError("页面没有加载成功，请重新打开应用。");
                }
            }

            @Override
            public void onReceivedHttpError(WebView view, WebResourceRequest request, WebResourceResponse response) {
                if (request.isForMainFrame() && response.getStatusCode() >= 400) {
                    showStartupError("服务返回异常（HTTP " + response.getStatusCode() + "），请重新打开应用。");
                }
            }
        });

        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
                if (filePathCallback != null) {
                    filePathCallback.onReceiveValue(null);
                }
                filePathCallback = callback;
                try {
                    Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
                    intent.addCategory(Intent.CATEGORY_OPENABLE);
                    intent.setType("*/*");
                    startActivityForResult(Intent.createChooser(intent, "选择 CSV / JSON 备份"), REQUEST_OPEN_FILE);
                    return true;
                } catch (Exception error) {
                    filePathCallback = null;
                    callback.onReceiveValue(null);
                    toastOnUi("无法打开文件选择器");
                    return false;
                }
            }
        });
    }

    private boolean isAllowedAppUri(Uri uri) {
        return uri != null
                && "http".equalsIgnoreCase(uri.getScheme())
                && "127.0.0.1".equals(uri.getHost())
                && serverPort > 0
                && uri.getPort() == serverPort
                && uri.getUserInfo() == null;
    }

    private void openInExternalBrowser(Uri uri) {
        try {
            Intent intent = new Intent(Intent.ACTION_VIEW, uri);
            intent.addCategory(Intent.CATEGORY_BROWSABLE);
            startActivity(intent);
        } catch (ActivityNotFoundException | SecurityException error) {
            toastOnUi("没有可打开此链接的应用");
        }
    }

    private static synchronized void ensurePythonStarted(Activity activity) {
        if (!Python.isStarted()) {
            Python.start(new AndroidPlatform(activity.getApplicationContext()));
        }
    }

    private void startMobileServer() {
        new Thread(() -> {
            try {
                ensurePythonStarted(MainActivity.this);
                File dataDir = new File(getFilesDir(), "ledger");
                if (!dataDir.exists() && !dataDir.mkdirs()) {
                    throw new IOException("无法创建账簿目录");
                }
                PyObject module = Python.getInstance().getModule("silverledger.embedded");
                PyObject info = module.callAttr("start_mobile_server", dataDir.getAbsolutePath());
                String base = info.callAttr("get", "base").toString();
                String url = info.callAttr("get", "url").toString();
                String cookie = info.callAttr("get", "cookie").toString();
                Uri baseUri = Uri.parse(base);
                int port = baseUri.getPort();
                if (!"http".equals(baseUri.getScheme()) || !"127.0.0.1".equals(baseUri.getHost())
                        || port <= 0 || !url.startsWith("http://127.0.0.1:" + port + "/m/") || cookie.isEmpty()) {
                    throw new IOException("本机服务返回了无效地址");
                }
                apiBase = base;
                sessionCookie = cookie;
                serverPort = port;
                runOnUiThread(() -> {
                    if (!isFinishing() && !isDestroyed() && webView != null) {
                        mainFrameFailed = false;
                        webView.loadUrl(url);
                    }
                });
            } catch (Throwable error) {
                Log.e(TAG, "无法启动本机服务", error);
                runOnUiThread(() -> {
                    if (!isFinishing() && !isDestroyed()) {
                        showStartupError("本机服务启动失败，请重新打开应用。");
                    }
                });
            }
        }, "pomu-server-start").start();
    }

    private void showStartupError(String message) {
        if (isFinishing() || isDestroyed()) {
            return;
        }
        mainFrameFailed = true;
        loadingProgress.setVisibility(View.GONE);
        loadingText.setText(message + "\n\n账簿仍保存在这台手机上，重新打开应用即可重试。");
        loadingPanel.setVisibility(View.VISIBLE);
        webView.setVisibility(View.INVISIBLE);
    }

    private void toastOnUi(String message) {
        runOnUiThread(() -> {
            if (!isFinishing() && !isDestroyed()) {
                Toast.makeText(MainActivity.this, message, Toast.LENGTH_SHORT).show();
            }
        });
    }

    private static int silverPalaceMatchScore(String packageName, String label) {
        String id = packageName == null ? "" : packageName.toLowerCase(Locale.ROOT);
        for (String exact : SILVER_PALACE_PACKAGES) {
            if (exact.equals(id)) {
                return 3;
            }
        }
        // 不同渠道的包名可能带后缀；包名能认出来时优先于只靠应用名匹配的其它应用。
        if (id.replace("_", "").replace("-", "").contains("silverpalace")) {
            return 2;
        }
        String compactLabel = label == null ? "" : label.replace(" ", "").replace("\u3000", "").toLowerCase(Locale.ROOT);
        if (compactLabel.contains("白银之城") || compactLabel.contains("白銀之城") || compactLabel.contains("silverpalace")) {
            return 1;
        }
        return 0;
    }

    private static String findSilverPalacePackage(Map<String, String> apps) {
        String found = null;
        int best = 0;
        for (Map.Entry<String, String> entry : apps.entrySet()) {
            int score = silverPalaceMatchScore(entry.getKey(), entry.getValue());
            if (score > best) {
                best = score;
                found = entry.getKey();
                if (score == 3) {
                    break;
                }
            }
        }
        return found;
    }

    private void showCaptureAppChooser() {
        if (CaptureState.isActive() || CaptureState.isStarting()) {
            toastOnUi("请先停止当前自动捕获");
            return;
        }
        try {
            PackageManager manager = getPackageManager();
            Intent launcher = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER);
            List<ResolveInfo> activities = manager.queryIntentActivities(launcher, 0);
            Map<String, String> apps = new LinkedHashMap<>();
            for (ResolveInfo info : activities) {
                if (info.activityInfo == null || info.activityInfo.applicationInfo == null) {
                    continue;
                }
                String packageName = info.activityInfo.applicationInfo.packageName;
                if (!getPackageName().equals(packageName) && !apps.containsKey(packageName)) {
                    CharSequence label = info.activityInfo.applicationInfo.loadLabel(manager);
                    apps.put(packageName, label == null ? packageName : label.toString());
                }
            }
            if (apps.isEmpty()) {
                toastOnUi("没有找到可捕获的应用，请先安装并打开游戏");
                return;
            }
            String preferred = findSilverPalacePackage(apps);
            if (preferred != null) {
                beginCapture(preferred, apps.get(preferred));
                return;
            }
            // 没找到《白银之城》时保留完整列表，方便玩家改选其它想捕获的游戏。
            toastOnUi("未找到《白银之城》，请选择要捕获的游戏");
            List<String> packages = new ArrayList<>(apps.keySet());
            packages.sort((left, right) -> apps.get(left).compareToIgnoreCase(apps.get(right)));
            String[] labels = new String[packages.size()];
            for (int i = 0; i < packages.size(); i++) {
                labels[i] = apps.get(packages.get(i));
            }
            new AlertDialog.Builder(this)
                    .setTitle("选择要捕获的游戏")
                    .setItems(labels, (dialog, which) -> {
                        String packageName = packages.get(which);
                        beginCapture(packageName, labels[which]);
                    })
                    .setNegativeButton("取消", null)
                    .show();
        } catch (Exception error) {
            Log.e(TAG, "无法列出可捕获的应用", error);
            toastOnUi("无法读取应用列表，请重试");
        }
    }

    private void beginCapture(String packageName, String label) {
        if (packageName == null || packageName.isEmpty() || packageName.length() > 255) {
            CaptureState.fail("没有选择要捕获的游戏。");
            return;
        }
        pendingCapturePackage = packageName;
        pendingCaptureLabel = label == null || label.trim().isEmpty() ? packageName : label;
        if (Build.VERSION.SDK_INT >= 33
                && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)
                != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS},
                    REQUEST_CAPTURE_NOTIFICATIONS);
            return;
        }
        continueCaptureAfterPermission();
    }

    private void continueCaptureAfterPermission() {
        String packageName = pendingCapturePackage;
        String label = pendingCaptureLabel;
        if (packageName == null) {
            return;
        }
        try {
            Intent consent = VpnService.prepare(this);
            if (consent != null) {
                startActivityForResult(consent, REQUEST_VPN_CONSENT);
                return;
            }
        } catch (Exception error) {
            pendingCapturePackage = null;
            pendingCaptureLabel = null;
            CaptureState.fail("无法请求本机 VPN 权限，请重试。");
            return;
        }
        startCaptureService(packageName, label);
    }

    private void startCaptureService(String packageName, String label) {
        pendingCapturePackage = null;
        pendingCaptureLabel = null;
        try {
            // 此刻还在本工具里的文字不是本次捕获所得；把现有内容作为基线，只接收之后变化的新文字。
            String clipboardBaseline = readClipboardText();
            CaptureState.beginStarting(packageName, label, clipboardBaseline);
            Intent intent = new Intent(this, CaptureVpnService.class)
                    .setAction(CaptureVpnService.ACTION_START)
                    .putExtra(CaptureVpnService.EXTRA_PACKAGE, packageName)
                    .putExtra(CaptureVpnService.EXTRA_LABEL, label);
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                startForegroundService(intent);
            } else {
                startService(intent);
            }
        } catch (Exception error) {
            Log.e(TAG, "无法启动自动捕获服务", error);
            CaptureState.fail("无法启动自动捕获，请重试。");
        }
    }

    private void stopCaptureService() {
        pendingCapturePackage = null;
        pendingCaptureLabel = null;
        CaptureState.markStopped();
        Intent stopIntent = new Intent(this, CaptureVpnService.class)
                .setAction(CaptureVpnService.ACTION_STOP);
        try {
            // VPN 建立后系统仍绑着服务，只调用 stopService 不会关闭 TUN；显式送达 ACTION_STOP 才能停止。
            startService(stopIntent);
        } catch (Exception error) {
            Log.e(TAG, "无法停止自动捕获服务", error);
            stopService(new Intent(this, CaptureVpnService.class));
        }
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == REQUEST_CAPTURE_NOTIFICATIONS) {
            // 即使不授予通知权限，前台服务仍可使用；权限只影响状态通知的显示。
            continueCaptureAfterPermission();
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQUEST_VPN_CONSENT) {
            String packageName = pendingCapturePackage;
            String label = pendingCaptureLabel;
            if (resultCode == RESULT_OK && packageName != null) {
                startCaptureService(packageName, label);
            } else {
                pendingCapturePackage = null;
                pendingCaptureLabel = null;
                CaptureState.fail("已取消 VPN 授权，自动捕获未开启。");
            }
            return;
        }
        if (requestCode == REQUEST_OPEN_FILE) {
            ValueCallback<Uri[]> callback = filePathCallback;
            filePathCallback = null;
            if (callback == null) {
                return;
            }
            Uri[] results = null;
            if (resultCode == RESULT_OK && data != null) {
                if (data.getClipData() != null) {
                    int count = data.getClipData().getItemCount();
                    ArrayList<Uri> uris = new ArrayList<>();
                    for (int i = 0; i < count; i++) {
                        Uri uri = data.getClipData().getItemAt(i).getUri();
                        if (uri != null) {
                            uris.add(uri);
                        }
                    }
                    if (!uris.isEmpty()) {
                        results = uris.toArray(new Uri[0]);
                    }
                } else if (data.getData() != null) {
                    results = new Uri[]{data.getData()};
                }
            }
            callback.onReceiveValue(results);
            return;
        }

        if (requestCode == REQUEST_SAVE_EXPORT) {
            Uri target = data != null ? data.getData() : null;
            byte[] bytes = pendingExport;
            String name = pendingExportName;
            boolean isAnalysisImage = pendingExportIsImage;
            boolean saved = false;
            if (resultCode == RESULT_OK && target != null && bytes != null) {
                try (OutputStream out = getContentResolver().openOutputStream(target, "w")) {
                    if (out == null) {
                        throw new IOException("无法写入所选位置");
                    }
                    out.write(bytes);
                    out.flush();
                    saved = true;
                } catch (Exception error) {
                    Log.e(TAG, "导出文件写入失败", error);
                }
            }
            pendingExport = null;
            pendingExportIsImage = false;
            completeExport();
            if (resultCode == RESULT_OK) {
                toastOnUi(saved
                        ? (isAnalysisImage ? "已保存分析表图片" : "已保存「" + name + "」")
                        : "保存失败，请重试");
            } else if (resultCode == RESULT_CANCELED) {
                toastOnUi(isAnalysisImage ? "已取消保存" : "已取消导出");
            }
        }
    }

    private void completeExport() {
        exportInFlight.set(false);
    }

    private String filenameFromDisposition(String disposition, String fallback) {
        if (disposition != null) {
            Matcher matcher = Pattern.compile("filename\\s*=\\s*\"?([^\";\\r\\n]+)\"?")
                    .matcher(disposition);
            if (matcher.find()) {
                String name = matcher.group(1).trim().replace('\\', '/');
                int slash = name.lastIndexOf('/');
                if (slash >= 0) {
                    name = name.substring(slash + 1);
                }
                name = name.replaceAll("[\\p{Cntrl}]", "").trim();
                if (!name.isEmpty() && !".".equals(name) && !"..".equals(name) && name.length() <= 160) {
                    return name;
                }
            }
        }
        return fallback;
    }

    private static boolean hasPngSignature(byte[] bytes) {
        if (bytes == null || bytes.length < 8) {
            return false;
        }
        int[] signature = {0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A};
        for (int i = 0; i < signature.length; i++) {
            if ((bytes[i] & 0xFF) != signature[i]) {
                return false;
            }
        }
        return true;
    }

    private static String safeAnalysisFilename(String requested) {
        String name = requested == null ? "" : requested.trim().replace('\\', '/');
        int slash = name.lastIndexOf('/');
        if (slash >= 0) {
            name = name.substring(slash + 1);
        }
        name = name.replaceAll("[\\p{Cntrl}]", "").trim();
        if (name.isEmpty() || ".".equals(name) || "..".equals(name)) {
            name = "pomu-analysis.png";
        }
        if (!name.toLowerCase(Locale.ROOT).endsWith(".png")) {
            name += ".png";
        }
        if (name.length() > 120) {
            name = "pomu-analysis.png";
        }
        return name;
    }

    private final class ExportBridge {
        @JavascriptInterface
        public void exportLedger(String accountKey, String format) {
            if (accountKey == null || accountKey.isEmpty() || accountKey.length() > 512) {
                return;
            }
            if (!"csv".equals(format) && !"json".equals(format)) {
                return;
            }
            final String base = apiBase;
            final String cookie = sessionCookie;
            if (base == null || cookie == null) {
                toastOnUi("本机服务尚未准备好，请稍后再试");
                return;
            }
            if (!exportInFlight.compareAndSet(false, true)) {
                toastOnUi("正在准备导出，请稍候…");
                return;
            }

            new Thread(() -> {
                HttpURLConnection connection = null;
                try {
                    String query = "account=" + URLEncoder.encode(accountKey, StandardCharsets.UTF_8.name())
                            + "&format=" + URLEncoder.encode(format, StandardCharsets.UTF_8.name());
                    URL url = new URL(new URL(base), "api/export?" + query);
                    connection = (HttpURLConnection) url.openConnection();
                    connection.setConnectTimeout(8000);
                    connection.setReadTimeout(30000);
                    connection.setRequestMethod("GET");
                    connection.setUseCaches(false);
                    connection.setInstanceFollowRedirects(false);
                    connection.setRequestProperty("Cookie", cookie);
                    connection.setRequestProperty("Accept", "text/csv, application/json");
                    int status = connection.getResponseCode();
                    if (status != 200) {
                        throw new IOException("HTTP " + status);
                    }

                    String mime = connection.getContentType();
                    if (mime == null || mime.isEmpty()) {
                        mime = "csv".equals(format) ? "text/csv" : "application/json";
                    }
                    int semicolon = mime.indexOf(';');
                    if (semicolon >= 0) {
                        mime = mime.substring(0, semicolon).trim();
                    }
                    final String finalMime = mime.isEmpty()
                            ? ("csv".equals(format) ? "text/csv" : "application/json")
                            : mime;
                    final String name = filenameFromDisposition(
                            connection.getHeaderField("Content-Disposition"),
                            "pomu-observer-export." + format);

                    long declaredLength = connection.getContentLengthLong();
                    if (declaredLength > MAX_EXPORT_BYTES) {
                        throw new IOException("导出文件过大");
                    }
                    ByteArrayOutputStream buffer = new ByteArrayOutputStream(
                            declaredLength > 0 ? (int) declaredLength : 8192);
                    byte[] chunk = new byte[8192];
                    long total = 0;
                    try (InputStream input = connection.getInputStream()) {
                        int read;
                        while ((read = input.read(chunk)) != -1) {
                            total += read;
                            if (total > MAX_EXPORT_BYTES) {
                                throw new IOException("导出文件过大");
                            }
                            buffer.write(chunk, 0, read);
                        }
                    }
                    final byte[] bytes = buffer.toByteArray();
                    runOnUiThread(() -> {
                        if (isFinishing() || isDestroyed()) {
                            completeExport();
                            return;
                        }
                        pendingExport = bytes;
                        pendingExportMime = finalMime;
                        pendingExportName = name;
                        pendingExportIsImage = false;
                        try {
                            Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT);
                            intent.addCategory(Intent.CATEGORY_OPENABLE);
                            intent.setType(finalMime);
                            intent.putExtra(Intent.EXTRA_TITLE, name);
                            startActivityForResult(intent, REQUEST_SAVE_EXPORT);
                        } catch (Exception error) {
                            Log.e(TAG, "无法打开保存面板", error);
                            pendingExport = null;
                            pendingExportIsImage = false;
                            completeExport();
                            Toast.makeText(MainActivity.this, "无法打开保存位置，请重试", Toast.LENGTH_SHORT).show();
                        }
                    });
                } catch (Exception error) {
                    Log.e(TAG, "导出失败", error);
                    runOnUiThread(() -> {
                        completeExport();
                        if (!isFinishing() && !isDestroyed()) {
                            Toast.makeText(MainActivity.this, "导出失败，请稍后重试", Toast.LENGTH_SHORT).show();
                        }
                    });
                } finally {
                    if (connection != null) {
                        connection.disconnect();
                    }
                }
            }, "pomu-export").start();
        }

        @JavascriptInterface
        public void saveAnalysisImage(String imageBase64, String requestedName) {
            if (imageBase64 == null || imageBase64.isEmpty()
                    || imageBase64.length() > MAX_ANALYSIS_BASE64_CHARS) {
                toastOnUi("分析表图片生成失败，请重试");
                return;
            }
            if (!exportInFlight.compareAndSet(false, true)) {
                toastOnUi("正在准备保存，请稍候…");
                return;
            }
            final byte[] bytes;
            try {
                bytes = Base64.decode(imageBase64, Base64.DEFAULT);
            } catch (IllegalArgumentException error) {
                completeExport();
                toastOnUi("分析表图片生成失败，请重试");
                return;
            }
            if (bytes.length == 0 || bytes.length > MAX_ANALYSIS_IMAGE_BYTES || !hasPngSignature(bytes)) {
                completeExport();
                toastOnUi("分析表图片生成失败，请重试");
                return;
            }
            final String name = safeAnalysisFilename(requestedName);
            runOnUiThread(() -> {
                if (isFinishing() || isDestroyed()) {
                    completeExport();
                    return;
                }
                pendingExport = bytes;
                pendingExportMime = "image/png";
                pendingExportName = name;
                pendingExportIsImage = true;
                try {
                    Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT);
                    intent.addCategory(Intent.CATEGORY_OPENABLE);
                    intent.setType("image/png");
                    intent.putExtra(Intent.EXTRA_TITLE, name);
                    startActivityForResult(intent, REQUEST_SAVE_EXPORT);
                } catch (Exception error) {
                    Log.e(TAG, "无法打开分析表图片保存面板", error);
                    pendingExport = null;
                    pendingExportIsImage = false;
                    completeExport();
                    Toast.makeText(MainActivity.this, "无法打开保存位置，请重试", Toast.LENGTH_SHORT).show();
                }
            });
        }

        @JavascriptInterface
        public void chooseCaptureApp() {
            runOnUiThread(() -> {
                if (!isFinishing() && !isDestroyed()) {
                    showCaptureAppChooser();
                }
            });
        }

        @JavascriptInterface
        public String captureState() {
            return CaptureState.snapshotJson();
        }

        @JavascriptInterface
        public String consumeCapturedText() {
            return CaptureState.consumeJson();
        }

        @JavascriptInterface
        public void stopCapture() {
            // 先把内存状态置为停止，避免网页刚完成导入时读到上一帧的 active。
            CaptureState.markStopped();
            runOnUiThread(() -> stopCaptureService());
        }
    }

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        if (webView != null && webView.canGoBack()) {
            webView.goBack();
        } else {
            super.onBackPressed();
        }
    }

    @Override
    protected void onDestroy() {
        clipboardHandler.removeCallbacksAndMessages(null);
        if (filePathCallback != null) {
            filePathCallback.onReceiveValue(null);
            filePathCallback = null;
        }
        pendingExport = null;
        pendingExportIsImage = false;
        if (webView != null) {
            webView.stopLoading();
            webView.setWebChromeClient(null);
            webView.removeJavascriptInterface("PomuNative");
            webView.destroy();
            webView = null;
        }
        super.onDestroy();
    }
}
