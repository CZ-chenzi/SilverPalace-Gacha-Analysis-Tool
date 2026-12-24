package cn.pomu.observer;

import java.util.Arrays;
import java.util.Locale;

/**
 * 只处理自动捕获所需的 IPv4 / UDP / DNS 报文，不依赖 Android API，便于在 JVM 上验证。
 * 输入是 TUN 上的原始 IP 包；目标域名的查询回 NXDOMAIN，其他域名由服务转发给上游。
 */
final class DnsPacket {
    static final String TARGET_HOST = "pd-release-cn-gacha.happyelement.com.cn";
    private static final int DNS_HEADER_BYTES = 12;
    private static final int MAX_NAME_JUMPS = 32;
    private static final int MAX_NAME_LABELS = 128;

    private DnsPacket() {
    }

    static final class Query {
        final byte[] packet;
        final int length;
        final int ipHeaderLength;
        final int sourcePort;
        final int destinationPort;
        final byte[] dns;
        final String host;
        final int questionEnd;

        private Query(byte[] packet, int length, int ipHeaderLength, int sourcePort,
                      int destinationPort, byte[] dns, String host, int questionEnd) {
            this.packet = packet;
            this.length = length;
            this.ipHeaderLength = ipHeaderLength;
            this.sourcePort = sourcePort;
            this.destinationPort = destinationPort;
            this.dns = dns;
            this.host = host;
            this.questionEnd = questionEnd;
        }
    }

    private static final class NameResult {
        final String name;
        final int end;

        NameResult(String name, int end) {
            this.name = name;
            this.end = end;
        }
    }

    /**
     * 解析发往虚拟 DNS（UDP 53）的 IPv4 DNS 查询。
     * 非 DNS、非 IPv4、分片包、响应包或畸形报文返回 null，直接忽略。
     */
    static Query parseQuery(byte[] packet, int length) {
        if (packet == null || length < 20 || length > packet.length) {
            return null;
        }
        int versionAndIhl = packet[0] & 0xFF;
        if ((versionAndIhl >>> 4) != 4) {
            return null;
        }
        int ipHeaderLength = (versionAndIhl & 0x0F) * 4;
        if (ipHeaderLength < 20 || ipHeaderLength + 8 + DNS_HEADER_BYTES > length) {
            return null;
        }
        int totalLength = u16(packet, 2);
        if (totalLength < ipHeaderLength + 8 + DNS_HEADER_BYTES || totalLength > length) {
            return null;
        }
        if ((packet[9] & 0xFF) != 17) {
            return null;
        }
        // 忽略分片：普通 DNS 查询不会分片，重组会不必要地扩大攻击面。
        if ((u16(packet, 6) & 0x3FFF) != 0) {
            return null;
        }
        int udpOffset = ipHeaderLength;
        int sourcePort = u16(packet, udpOffset);
        int destinationPort = u16(packet, udpOffset + 2);
        int udpLength = u16(packet, udpOffset + 4);
        if (destinationPort != 53 || sourcePort == 0
                || udpLength < 8 + DNS_HEADER_BYTES
                || udpLength > totalLength - ipHeaderLength) {
            return null;
        }
        int dnsLength = udpLength - 8;
        int dnsOffset = udpOffset + 8;
        byte[] dns = Arrays.copyOfRange(packet, dnsOffset, dnsOffset + dnsLength);
        if ((u16(dns, 2) & 0x8000) != 0 || u16(dns, 4) != 1) {
            return null;
        }
        NameResult name = parseName(dns, DNS_HEADER_BYTES, dns.length);
        if (name == null || name.end + 4 > dns.length) {
            return null;
        }
        String host = name.name.toLowerCase(Locale.ROOT);
        if (host.endsWith(".")) {
            host = host.substring(0, host.length() - 1);
        }
        if (host.isEmpty()) {
            return null;
        }
        // 复制原包，后续转发会在读取线程之外使用，不能让下一次 read 覆盖它。
        byte[] original = Arrays.copyOf(packet, totalLength);
        return new Query(original, totalLength, ipHeaderLength, sourcePort,
                destinationPort, dns, host, name.end + 4);
    }

    private static NameResult parseName(byte[] data, int offset, int limit) {
        if (offset < 0 || offset >= limit) {
            return null;
        }
        StringBuilder name = new StringBuilder();
        int cursor = offset;
        int end = -1;
        int jumps = 0;
        int labels = 0;
        while (cursor < limit) {
            int length = data[cursor] & 0xFF;
            if (length == 0) {
                cursor++;
                if (end < 0) {
                    end = cursor;
                }
                return new NameResult(name.toString(), end);
            }
            if ((length & 0xC0) == 0xC0) {
                if (cursor + 1 >= limit) {
                    return null;
                }
                if (end < 0) {
                    end = cursor + 2;
                }
                int pointer = ((length & 0x3F) << 8) | (data[cursor + 1] & 0xFF);
                if (pointer >= limit || ++jumps > MAX_NAME_JUMPS) {
                    return null;
                }
                cursor = pointer;
                continue;
            }
            if ((length & 0xC0) != 0) {
                return null;
            }
            cursor++;
            if (length > limit - cursor || ++labels > MAX_NAME_LABELS) {
                return null;
            }
            if (name.length() > 0) {
                name.append('.');
            }
            for (int i = 0; i < length; i++) {
                name.append((char) (data[cursor + i] & 0xFF));
            }
            cursor += length;
        }
        return null;
    }

    /** 用原查询的问题区构造一个最小的 NXDOMAIN 响应（不包含权威/附加记录）。 */
    static byte[] buildNxdomain(Query query) {
        int questionLength = query.questionEnd - DNS_HEADER_BYTES;
        byte[] response = new byte[DNS_HEADER_BYTES + questionLength];
        response[0] = query.dns[0];
        response[1] = query.dns[1];
        // QR=1、保留 opcode 与 RD，RA=1、RCODE=NXDOMAIN(3)。
        int requestFlags = u16(query.dns, 2);
        int flags = 0x8080 | 0x0003 | (requestFlags & 0x7800) | (requestFlags & 0x0100);
        putU16(response, 2, flags);
        putU16(response, 4, 1);
        System.arraycopy(query.dns, DNS_HEADER_BYTES, response, DNS_HEADER_BYTES, questionLength);
        return response;
    }

    /**
     * 把 DNS 负载包装成经同一 TUN 发回查询方的 IPv4/UDP 包，交换源/目的地址和端口并重算校验和。
     * DNS 负载不是查询（例如上游返回的非法报文）时返回 null。
     */
    static byte[] buildUdpResponse(Query query, byte[] dnsResponse) {
        if (query == null || dnsResponse == null || dnsResponse.length < DNS_HEADER_BYTES) {
            return null;
        }
        int totalLength = query.ipHeaderLength + 8 + dnsResponse.length;
        if (totalLength > 65535) {
            return null;
        }
        byte[] out = new byte[totalLength];
        System.arraycopy(query.packet, 0, out, 0, query.ipHeaderLength);
        out[0] = (byte) (0x40 | (query.ipHeaderLength / 4));
        out[1] = 0;
        putU16(out, 2, totalLength);
        putU16(out, 4, (u16(out, 4) + 1) & 0xFFFF);
        putU16(out, 6, 0x4000);
        out[8] = 64;
        out[9] = 17;
        out[10] = 0;
        out[11] = 0;
        // 原源地址 → 新目的地址，原目的地址 → 新源地址。
        System.arraycopy(query.packet, 12, out, 16, 4);
        System.arraycopy(query.packet, 16, out, 12, 4);
        int ipChecksum = checksum(out, 0, query.ipHeaderLength, 0);
        putU16(out, 10, ipChecksum);

        int udpOffset = query.ipHeaderLength;
        int udpLength = 8 + dnsResponse.length;
        putU16(out, udpOffset, query.destinationPort);
        putU16(out, udpOffset + 2, query.sourcePort);
        putU16(out, udpOffset + 4, udpLength);
        putU16(out, udpOffset + 6, 0);
        System.arraycopy(dnsResponse, 0, out, udpOffset + 8, dnsResponse.length);

        int pseudoSum = fold(sumWords(out, 12, 8, 0) + 17 + udpLength);
        int udpChecksum = (~fold(pseudoSum + sumWords(out, udpOffset, udpLength, 0))) & 0xFFFF;
        if (udpChecksum == 0) {
            udpChecksum = 0xFFFF;
        }
        putU16(out, udpOffset + 6, udpChecksum);
        return out;
    }

    private static int checksum(byte[] data, int offset, int length, int initial) {
        return (~fold(sumWords(data, offset, length, initial))) & 0xFFFF;
    }

    private static int sumWords(byte[] data, int offset, int length, int sum) {
        int end = offset + length;
        for (int i = offset; i < end; i += 2) {
            int high = data[i] & 0xFF;
            int low = i + 1 < end ? data[i + 1] & 0xFF : 0;
            sum += (high << 8) | low;
        }
        return sum;
    }

    private static int fold(int sum) {
        while ((sum >>> 16) != 0) {
            sum = (sum & 0xFFFF) + (sum >>> 16);
        }
        return sum;
    }

    private static int u16(byte[] data, int offset) {
        return ((data[offset] & 0xFF) << 8) | (data[offset + 1] & 0xFF);
    }

    private static void putU16(byte[] data, int offset, int value) {
        data[offset] = (byte) ((value >>> 8) & 0xFF);
        data[offset + 1] = (byte) (value & 0xFF);
    }
}
