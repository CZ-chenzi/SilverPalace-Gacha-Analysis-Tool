package cn.pomu.observer;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ServiceInfo;
import android.net.ConnectivityManager;
import android.net.LinkProperties;
import android.net.Network;
import android.net.VpnService;
import android.os.Build;
import android.os.ParcelFileDescriptor;
import android.util.Log;

import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * 仅让所选游戏在查询破幕记录域名时收到 NXDOMAIN；其他域名透传，其他应用不经过此 VPN。
 * 不修改系统 hosts，不抓 TLS 内容，也不保存任何链接或剪贴板文字。
 */
public final class CaptureVpnService extends VpnService {
    private static final String TAG = "PomuCaptureVpn";
    static final String ACTION_START = "cn.pomu.observer.action.START_CAPTURE";
    static final String ACTION_STOP = "cn.pomu.observer.action.STOP_CAPTURE";
    static final String EXTRA_PACKAGE = "capture_package";
    static final String EXTRA_LABEL = "capture_label";

    private static final String CHANNEL_ID = "pomu_capture_vpn";
    private static final int NOTIFICATION_ID = 23017;
    private static final String VIRTUAL_ADDRESS = "10.77.0.1";
    private static final String VIRTUAL_DNS = "10.77.0.2";

    private final Object tunnelLock = new Object();
    private volatile boolean running;
    private ParcelFileDescriptor tunnel;
    private FileOutputStream tunnelOutput;
    private Thread readerThread;
    private ExecutorService forwarders;

    @Override
    public void onCreate() {
        super.onCreate();
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            NotificationManager manager = getSystemService(NotificationManager.class);
            if (manager != null && manager.getNotificationChannel(CHANNEL_ID) == null) {
                NotificationChannel channel = new NotificationChannel(
                        CHANNEL_ID, "自动捕获状态", NotificationManager.IMPORTANCE_LOW);
                channel.setDescription("仅在本机拦截所选游戏的破幕记录域名，不使用远程 VPN。");
                channel.setShowBadge(false);
                manager.createNotificationChannel(channel);
            }
        }
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        String action = intent == null ? null : intent.getAction();
        if (ACTION_STOP.equals(action)) {
            shutdownTunnel();
            CaptureState.markStopped();
            stopForeground(STOP_FOREGROUND_REMOVE);
            stopSelf();
            return START_NOT_STICKY;
        }
        if (!ACTION_START.equals(action) || intent == null) {
            stopSelf(startId);
            return START_NOT_STICKY;
        }
        String packageName = intent.getStringExtra(EXTRA_PACKAGE);
        String label = intent.getStringExtra(EXTRA_LABEL);
        if (packageName == null || packageName.isEmpty()) {
            CaptureState.fail("没有选择要捕获的游戏。");
            stopSelf(startId);
            return START_NOT_STICKY;
        }
        if (label == null || label.trim().isEmpty()) {
            label = packageName;
        }
        if (label.length() > 48) {
            label = label.substring(0, 48) + "…";
        }

        startInForeground(label);
        // MainActivity 在启动服务前记录了本次捕获的时间和剪贴板基线，这里不能重置它。

        // 重新开始时先关闭旧 TUN；旧读取线程会在 finally 中自行退出。
        shutdownTunnel();
        ParcelFileDescriptor descriptor = null;
        try {
            VpnService.Builder builder = new VpnService.Builder()
                    .setSession("观测站 · 自动捕获")
                    .setMtu(1500)
                    .addAddress(VIRTUAL_ADDRESS, 32)
                    .addDnsServer(VIRTUAL_DNS)
                    .addRoute(VIRTUAL_DNS, 32)
                    .setBlocking(true)
                    .addAllowedApplication(packageName);
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                builder.setMetered(false);
            }
            descriptor = builder.establish();
        } catch (PackageManager.NameNotFoundException error) {
            Log.e(TAG, "找不到所选游戏应用：" + packageName, error);
            CaptureState.fail("找不到所选游戏应用，请重新选择。");
        } catch (Exception error) {
            Log.e(TAG, "无法建立本机 VPN", error);
            StringBuilder detail = new StringBuilder();
            detail.append(error.getClass().getSimpleName());
            if (error.getMessage() != null && !error.getMessage().isEmpty()) {
                detail.append("：").append(error.getMessage());
            }
            CaptureState.fail("无法建立本机 VPN，请检查系统授权后重试。\n错误信息：" + detail);
        }
        if (descriptor == null) {
            if (!CaptureState.hasError()) {
                Log.e(TAG, "VpnService.Builder.establish() 返回了空值。");
                CaptureState.fail("系统没有允许建立本机 VPN，请重试并选择“确定”。");
            }
            stopForeground(STOP_FOREGROUND_REMOVE);
            stopSelf();
            return START_NOT_STICKY;
        }

        try {
            FileOutputStream output = new FileOutputStream(descriptor.getFileDescriptor());
            synchronized (tunnelLock) {
                tunnel = descriptor;
                tunnelOutput = output;
                running = true;
            }
        } catch (Exception error) {
            try {
                descriptor.close();
            } catch (IOException ignored) {
            }
            CaptureState.fail("无法读取本机 VPN，请重新开启自动捕获。");
            stopForeground(STOP_FOREGROUND_REMOVE);
            stopSelf();
            return START_NOT_STICKY;
        }

        CaptureState.markActive(packageName, label);
        startReader(descriptor);
        return START_NOT_STICKY;
    }

    private void startReader(final ParcelFileDescriptor descriptor) {
        forwarders = Executors.newFixedThreadPool(4, new ThreadFactory() {
            private final AtomicInteger count = new AtomicInteger();

            @Override
            public Thread newThread(Runnable runnable) {
                Thread thread = new Thread(runnable,
                        "pomu-capture-forward-" + count.incrementAndGet());
                thread.setDaemon(true);
                return thread;
            }
        });
        readerThread = new Thread(() -> {
            byte[] buffer = new byte[32767];
            try (InputStream input = new FileInputStream(descriptor.getFileDescriptor())) {
                while (running) {
                    int length;
                    try {
                        length = input.read(buffer);
                    } catch (IOException error) {
                        break;
                    }
                    if (length <= 0) {
                        continue;
                    }
                    DnsPacket.Query query = DnsPacket.parseQuery(buffer, length);
                    if (query == null) {
                        continue;
                    }
                    if (DnsPacket.TARGET_HOST.equals(query.host)) {
                        byte[] dns = DnsPacket.buildNxdomain(query);
                        byte[] reply = DnsPacket.buildUdpResponse(query, dns);
                        try {
                            if (!writePacket(reply)) {
                                break;
                            }
                        } catch (IOException error) {
                            break;
                        }
                    } else {
                        try {
                            ExecutorService pool = forwarders;
                            if (pool != null) {
                                pool.execute(() -> forward(query));
                            }
                        } catch (RejectedExecutionException ignored) {
                        }
                    }
                }
            } catch (IOException ignored) {
            } finally {
                onReaderStopped(descriptor);
            }
        }, "pomu-capture-dns-reader");
        readerThread.setDaemon(true);
        readerThread.start();
    }

    private void onReaderStopped(ParcelFileDescriptor descriptor) {
        boolean unexpected;
        synchronized (tunnelLock) {
            unexpected = running && tunnel == descriptor;
            if (unexpected) {
                running = false;
            }
        }
        if (unexpected) {
            CaptureState.fail("自动捕获已中断，请重新开启。");
            stopForeground(STOP_FOREGROUND_REMOVE);
            stopSelf();
        }
    }

    private boolean writePacket(byte[] packet) throws IOException {
        if (packet == null) {
            return true;
        }
        synchronized (tunnelLock) {
            if (!running || tunnelOutput == null) {
                return false;
            }
            tunnelOutput.write(packet);
            tunnelOutput.flush();
            return true;
        }
    }

    private void forward(DnsPacket.Query query) {
        List<InetAddress> servers = upstreamServers();
        for (InetAddress server : servers) {
            if (!running) {
                return;
            }
            try (DatagramSocket socket = new DatagramSocket()) {
                protect(socket);
                socket.setSoTimeout(2200);
                socket.connect(server, 53);
                DatagramPacket request = new DatagramPacket(query.dns, query.dns.length, server, 53);
                socket.send(request);
                byte[] buffer = new byte[4096];
                DatagramPacket response = new DatagramPacket(buffer, buffer.length);
                socket.receive(response);
                if (response.getLength() < 12) {
                    continue;
                }
                byte[] answer = Arrays.copyOf(response.getData(), response.getLength());
                byte[] wrapped = DnsPacket.buildUdpResponse(query, answer);
                if (wrapped != null) {
                    writePacket(wrapped);
                }
                return;
            } catch (IOException ignored) {
                // 换下一条 DNS；全部失败时客户端会按自己的策略重试或报网络错误。
            }
        }
    }

    private List<InetAddress> upstreamServers() {
        Set<InetAddress> servers = new LinkedHashSet<>();
        try {
            ConnectivityManager manager =
                    (ConnectivityManager) getSystemService(CONNECTIVITY_SERVICE);
            if (manager != null) {
                addDns(manager.getLinkProperties(manager.getActiveNetwork()), servers);
                if (servers.isEmpty()) {
                    for (Network network : manager.getAllNetworks()) {
                        addDns(manager.getLinkProperties(network), servers);
                    }
                }
            }
        } catch (Exception ignored) {
        }
        // 有些厂商把 VPN 的虚拟 DNS 也报告为 active network 的 DNS，另外准备可靠的公共解析。
        for (String fallback : new String[]{"223.5.5.5", "119.29.29.29"}) {
            try {
                InetAddress address = InetAddress.getByName(fallback);
                if (isUsable(address)) {
                    servers.add(address);
                }
            } catch (Exception ignored) {
            }
        }
        return new ArrayList<>(servers);
    }

    private void addDns(LinkProperties properties, Set<InetAddress> output) {
        if (properties == null) {
            return;
        }
        for (InetAddress address : properties.getDnsServers()) {
            if (isUsable(address)) {
                output.add(address);
            }
        }
    }

    private boolean isUsable(InetAddress address) {
        return address != null
                && !address.isAnyLocalAddress()
                && !address.isLoopbackAddress()
                && !address.isLinkLocalAddress()
                && !address.isMulticastAddress()
                && !VIRTUAL_DNS.equals(address.getHostAddress());
    }

    private void startInForeground(String label) {
        Notification notification = buildNotification(label);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
            startForeground(NOTIFICATION_ID, notification,
                    ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
        } else {
            startForeground(NOTIFICATION_ID, notification);
        }
    }

    private Notification buildNotification(String label) {
        Intent openIntent = new Intent(this, MainActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        PendingIntent open = PendingIntent.getActivity(
                this, 7001, openIntent,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Intent stopIntent = new Intent(this, CaptureVpnService.class).setAction(ACTION_STOP);
        PendingIntent stop = PendingIntent.getService(
                this, 7002, stopIntent,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder builder = Build.VERSION.SDK_INT >= Build.VERSION_CODES.O
                ? new Notification.Builder(this, CHANNEL_ID)
                : new Notification.Builder(this);
        return builder
                .setSmallIcon(R.mipmap.ic_launcher)
                .setContentTitle("自动捕获已开启")
                .setContentText("仅在「" + label + "」查询破幕记录域名时拦截，复制错误页文字后回到观测站")
                .setContentIntent(open)
                .setOngoing(true)
                .setOnlyAlertOnce(true)
                .setShowWhen(false)
                .setCategory(Notification.CATEGORY_SERVICE)
                .addAction(0, "停止", stop)
                .build();
    }

    private void shutdownTunnel() {
        ParcelFileDescriptor oldTunnel;
        FileOutputStream oldOutput;
        ExecutorService oldPool;
        Thread oldReader;
        synchronized (tunnelLock) {
            running = false;
            oldTunnel = tunnel;
            oldOutput = tunnelOutput;
            tunnel = null;
            tunnelOutput = null;
            oldPool = forwarders;
            forwarders = null;
            oldReader = readerThread;
            readerThread = null;
        }
        if (oldPool != null) {
            oldPool.shutdownNow();
        }
        if (oldOutput != null) {
            try {
                oldOutput.close();
            } catch (IOException ignored) {
            }
        }
        if (oldTunnel != null) {
            try {
                oldTunnel.close();
            } catch (IOException ignored) {
            }
        }
        if (oldReader != null) {
            oldReader.interrupt();
        }
    }

    @Override
    public void onRevoke() {
        boolean wasActive = CaptureState.isActive();
        shutdownTunnel();
        if (wasActive) {
            CaptureState.fail("VPN 已被系统或其他应用断开，自动捕获已停止。");
        } else {
            CaptureState.markStopped();
        }
        stopForeground(STOP_FOREGROUND_REMOVE);
        stopSelf();
    }

    @Override
    public void onTaskRemoved(Intent rootIntent) {
        shutdownTunnel();
        CaptureState.markStopped();
        stopForeground(STOP_FOREGROUND_REMOVE);
        stopSelf();
        super.onTaskRemoved(rootIntent);
    }

    @Override
    public void onDestroy() {
        shutdownTunnel();
        if (CaptureState.isActive() || CaptureState.isStarting()) {
            CaptureState.markStopped();
        }
        stopForeground(STOP_FOREGROUND_REMOVE);
        super.onDestroy();
    }
}
