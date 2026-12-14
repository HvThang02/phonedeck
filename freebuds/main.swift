// FreeBudsCtl - đổi chế độ chống ồn tai nghe HUAWEI FreeBuds từ macOS.
// Giao thức tham khảo từ OpenFreebuds (GPL-3.0): https://github.com/melianmiko/OpenFreebuds
//
// Dùng: FreeBudsCtl off | anc | aware | status | battery
// Biến môi trường FREEBUDS_NAME: lọc theo tên tai nghe (mặc định "FreeBuds").
import Foundation
import IOBluetooth

let MODES: [String: UInt8] = ["off": 0, "anc": 1, "aware": 2]
let MODE_NAMES: [UInt8: String] = [0: "Tắt chống ồn", 1: "Chống ồn", 2: "Xuyên âm"]

func log(_ s: String) { FileHandle.standardError.write((s + "\n").data(using: .utf8)!) }
func finish(_ ok: Bool, _ msg: String) -> Never {
    print(msg)
    fflush(stdout)
    exit(ok ? 0 : 1)
}

// ---------------------------------------------------------------- gói tin

func crc16xmodem(_ data: [UInt8]) -> UInt16 {
    var crc: UInt16 = 0
    for b in data {
        crc ^= UInt16(b) << 8
        for _ in 0..<8 { crc = (crc & 0x8000) != 0 ? (crc << 1) ^ 0x1021 : (crc << 1) }
    }
    return crc
}

func buildPacket(_ cmd: [UInt8], _ params: [(UInt8, [UInt8])]) -> [UInt8] {
    var body = cmd
    for (t, v) in params { body += [t, UInt8(v.count)] + v }
    let len = body.count + 1
    var p: [UInt8] = [0x5A, UInt8(len >> 8), UInt8(len & 0xFF), 0x00] + body
    let c = crc16xmodem(p)
    p += [UInt8(c >> 8), UInt8(c & 0xFF)]
    return p
}

struct Packet { let cmd: [UInt8]; let params: [UInt8: [UInt8]] }

/// Tách các gói tin hoàn chỉnh ra khỏi buffer.
func parsePackets(_ buf: inout [UInt8]) -> [Packet] {
    var out: [Packet] = []
    while true {
        guard let start = buf.firstIndex(of: 0x5A) else { buf.removeAll(); break }
        if start > 0 { buf.removeFirst(start) }
        guard buf.count >= 4 else { break }
        let len = Int(buf[1]) << 8 | Int(buf[2])
        let total = 3 + len + 2
        guard len >= 3, buf.count >= total else { if len < 3 { buf.removeFirst() ; continue }; break }
        let pkt = Array(buf[0..<total])
        buf.removeFirst(total)
        let cmd = Array(pkt[4..<6])
        var params: [UInt8: [UInt8]] = [:]
        var pos = 6
        while pos + 1 < 3 + len {
            let t = pkt[pos], l = Int(pkt[pos + 1])
            guard pos + 2 + l <= pkt.count - 2 else { break }
            params[t] = Array(pkt[(pos + 2)..<(pos + 2 + l)])
            pos += 2 + l
        }
        out.append(Packet(cmd: cmd, params: params))
    }
    return out
}

// ---------------------------------------------------------------- bluetooth

final class Link: NSObject, IOBluetoothRFCOMMChannelDelegate {
    var buf: [UInt8] = []
    var packets: [Packet] = []
    var closed = false

    func rfcommChannelData(_ ch: IOBluetoothRFCOMMChannel!, data ptr: UnsafeMutableRawPointer!, length: Int) {
        buf += Array(UnsafeRawBufferPointer(start: ptr, count: length))
        packets += parsePackets(&buf)
    }
    func rfcommChannelClosed(_ ch: IOBluetoothRFCOMMChannel!) { closed = true }
}

func spin(_ seconds: Double, until done: () -> Bool) -> Bool {
    let end = Date().addingTimeInterval(seconds)
    while Date() < end {
        if done() { return true }
        RunLoop.current.run(mode: .default, before: Date().addingTimeInterval(0.05))
    }
    return done()
}

func send(_ ch: IOBluetoothRFCOMMChannel, _ bytes: [UInt8]) -> Bool {
    var data = bytes
    let r = data.withUnsafeMutableBytes { ch.writeSync($0.baseAddress, length: UInt16($0.count)) }
    log("-> \(bytes.map { String(format: "%02x", $0) }.joined()) [\(r == kIOReturnSuccess ? "ok" : String(r))]")
    return r == kIOReturnSuccess
}

/// Gửi gói tin rồi chờ gói trả lời có cùng mã lệnh.
func request(_ ch: IOBluetoothRFCOMMChannel, _ link: Link, _ cmd: [UInt8],
             _ params: [(UInt8, [UInt8])], wait: [UInt8], timeout: Double = 3) -> Packet? {
    link.packets.removeAll()
    guard send(ch, buildPacket(cmd, params)) else { return nil }
    var found: Packet?
    _ = spin(timeout) {
        found = link.packets.first { $0.cmd == wait }
        return found != nil || link.closed
    }
    for p in link.packets {
        log("<- cmd=\(p.cmd.map { String(format: "%02x", $0) }.joined()) params=\(p.params.mapValues { $0.map { String(format: "%02x", $0) }.joined() })")
    }
    return found
}

func readMode(_ ch: IOBluetoothRFCOMMChannel, _ link: Link) -> UInt8? {
    guard let p = request(ch, link, [0x2B, 0x2A], [(1, []), (2, [])], wait: [0x2B, 0x2A]),
          let d = p.params[1], d.count == 2 else { return nil }
    return d[1]
}

// ---------------------------------------------------------------- main

let args = CommandLine.arguments
let action = args.count > 1 ? args[1].lowercased() : "status"
guard action == "status" || action == "battery" || MODES[action] != nil else {
    finish(false, "Dùng: FreeBudsCtl off|anc|aware|status|battery")
}

let filter = ProcessInfo.processInfo.environment["FREEBUDS_NAME"] ?? "FreeBuds"
let paired = (IOBluetoothDevice.pairedDevices() as? [IOBluetoothDevice]) ?? []
log("Thiết bị đã ghép đôi: \(paired.map { "\($0.name ?? "?") [\($0.isConnected() ? "đang kết nối" : "không kết nối")]" })")
let matches = paired.filter { ($0.name ?? "").localizedCaseInsensitiveContains(filter) }
guard let dev = matches.first(where: { $0.isConnected() }) ?? matches.first else {
    finish(false, "Không tìm thấy tai nghe tên chứa \"\(filter)\" đã ghép đôi với Mac")
}
guard dev.isConnected() else { finish(false, "\(dev.name ?? "Tai nghe") chưa kết nối với Mac") }

// Kênh RFCOMM: lấy từ SDP nếu có, nếu không thì thử 1 (đời mới) rồi 16 (đời cũ)
var channels: [BluetoothRFCOMMChannelID] = []
if let rec = dev.getServiceRecord(for: IOBluetoothSDPUUID(uuid16: 0x1101)) {
    var id: BluetoothRFCOMMChannelID = 0
    if rec.getRFCOMMChannelID(&id) == kIOReturnSuccess { channels.append(id) }
}
for c: BluetoothRFCOMMChannelID in [1, 16] where !channels.contains(c) { channels.append(c) }

for chID in channels {
    let link = Link()
    var channel: IOBluetoothRFCOMMChannel?
    let r = dev.openRFCOMMChannelSync(&channel, withChannelID: chID, delegate: link)
    guard r == kIOReturnSuccess, let ch = channel else {
        log("Kênh \(chID): không mở được (\(r))")
        continue
    }
    log("Kênh \(chID): đã mở")
    defer { ch.close() }

    if action == "battery" {
        // Pin (theo OpenFreebuds): lệnh 01 08; tham số 1 = pin chung, 2 = [trái, phải, hộp], 3 = đang sạc
        guard let p = request(ch, link, [0x01, 0x08], [(1, []), (2, []), (3, [])], wait: [0x01, 0x08]) else {
            log("Kênh \(chID): không trả lời pin")
            ch.close()
            continue
        }
        var s = "PIN"
        if let g = p.params[1], let v = g.first { s += " G=\(v)" }
        if let d = p.params[2], d.count >= 3 { s += " L=\(d[0]) R=\(d[1]) C=\(d[2])" }
        ch.close()
        finish(true, s)
    }

    // Thử đọc chế độ hiện tại để xác nhận đúng kênh
    let before = readMode(ch, link)
    if before == nil && action == "status" { log("Kênh \(chID): không trả lời"); ch.close(); continue }

    if action == "status" {
        finish(true, "Tai nghe: \(MODE_NAMES[before!] ?? "chế độ \(before!)")")
    }

    let mode = MODES[action]!
    _ = request(ch, link, [0x2B, 0x04], [(1, [mode, 0xFF])], wait: [0x2B, 0x04])
    let after = readMode(ch, link)
    if let after = after {
        if after == mode { ch.close(); finish(true, MODE_NAMES[mode]!) }
        ch.close()
        finish(false, "Đã gửi lệnh nhưng tai nghe đang ở: \(MODE_NAMES[after] ?? "\(after)")")
    }
    if before == nil {
        log("Kênh \(chID): không trả lời, thử kênh khác")
        ch.close()
        continue
    }
    ch.close()
    finish(true, "Đã gửi lệnh: \(MODE_NAMES[mode]!)")
}
finish(false, "Không nói chuyện được với tai nghe (đã thử kênh \(channels.map(String.init).joined(separator: ", ")))")
