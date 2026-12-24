package cn.pomu.observer;

import org.json.JSONException;
import org.json.JSONObject;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 自动捕获的内存状态。剪贴板原文只在内存里等到网页读取一次，不写入磁盘、日志或通知。
 */
final class CaptureState {
    private static boolean active;
    private static boolean starting;
    private static String packageName = "";
    private static String appLabel = "";
    private static String lastError = "";
    private static String pendingText;
    private static long nextPendingId;
    private static long pendingId;
    // 跟随进程/服务生命周期，而不是跟随 Activity 实例：回到游戏时 Activity 可能被系统重建。
    private static String lastClipboardText;
    private static long captureStartedAtMillis;
    private static final Pattern CAPTURE_LINK_TIMESTAMP =
            Pattern.compile("(?:timestamp|tamp)=(\\d{10,13})(?!\\d)");

    private CaptureState() {
    }

    static synchronized void beginStarting(String packageName, String label, String clipboardBaseline) {
        active = false;
        starting = true;
        CaptureState.packageName = packageName == null ? "" : packageName;
        appLabel = label == null ? "" : label;
        lastError = "";
        pendingText = null;
        pendingId = 0;
        lastClipboardText = clipboardBaseline == null ? "" : clipboardBaseline;
        captureStartedAtMillis = System.currentTimeMillis();
    }

    static synchronized void markActive(String packageName, String label) {
        active = true;
        starting = false;
        CaptureState.packageName = packageName == null ? "" : packageName;
        appLabel = label == null ? "" : label;
        lastError = "";
    }

    static synchronized void markStopped() {
        active = false;
        starting = false;
        lastError = "";
        pendingText = null;
        pendingId = 0;
        lastClipboardText = null;
        captureStartedAtMillis = 0;
    }

    static synchronized void fail(String message) {
        active = false;
        starting = false;
        pendingText = null;
        pendingId = 0;
        lastClipboardText = null;
        captureStartedAtMillis = 0;
        lastError = message == null ? "" : message;
    }

    static synchronized boolean isActive() {
        return active;
    }

    static synchronized boolean isStarting() {
        return starting;
    }

    static synchronized boolean hasError() {
        return !lastError.isEmpty();
    }

    static synchronized String packageName() {
        return packageName;
    }

    static synchronized String appLabel() {
        return appLabel;
    }

    static synchronized boolean offerPending(String text) {
        if (!active || text == null || text.isEmpty()) {
            return false;
        }
        // 开启捕获时已在剪贴板里的旧错误页不是这次捕获的；重新复制同一段旧文字也不接收。
        if (text.equals(lastClipboardText)) {
            return false;
        }
        // 额外的独立保护：新链接由游戏在开启后生成，时间戳应晚于本次开始时。
        // 个别系统可能不允许启动瞬间读取剪贴板；时间戳仍能挡住以前的旧链接。
        // 若文字里没有可解析的时间戳（不常见），不以未经官方承诺的 TTL 拒绝。
        Matcher timestamp = CAPTURE_LINK_TIMESTAMP.matcher(text);
        if (timestamp.find()) {
            try {
                long generatedAt = Long.parseLong(timestamp.group(1));
                if (timestamp.group(1).length() < 12) {
                    generatedAt *= 1000;
                }
                if (captureStartedAtMillis > 0 && generatedAt + 5000 < captureStartedAtMillis) {
                    return false;
                }
            } catch (NumberFormatException ignored) {
                // 时间戳格式异常时仍交给完整链接校验和官方服务判断。
            }
        }
        lastClipboardText = text;
        nextPendingId++;
        pendingId = nextPendingId;
        pendingText = text;
        return true;
    }

    static synchronized String snapshotJson() {
        try {
            JSONObject state = new JSONObject();
            state.put("active", active);
            state.put("starting", starting);
            state.put("packageName", packageName);
            state.put("label", appLabel);
            state.put("pendingId", pendingText == null ? 0 : pendingId);
            state.put("lastError", lastError);
            return state.toString();
        } catch (JSONException error) {
            return "{}";
        }
    }

    static synchronized String consumeJson() {
        try {
            JSONObject result = new JSONObject();
            if (pendingText == null) {
                result.put("id", 0);
                result.put("text", "");
            } else {
                result.put("id", pendingId);
                result.put("text", pendingText);
                pendingText = null;
                pendingId = 0;
            }
            return result.toString();
        } catch (JSONException error) {
            return "{\"id\":0,\"text\":\"\"}";
        }
    }
}
