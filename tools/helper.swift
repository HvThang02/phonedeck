// PhoneDeckHelper: gửi phím tắt và click chuột thay cho PhoneDeck.
// Là một app riêng để macOS cấp quyền Accessibility cho đúng nó (một lần).
//
//   PhoneDeckHelper check            kiểm tra / xin quyền
//   PhoneDeckHelper key cmd+shift+p  gửi tổ hợp phím
//   PhoneDeckHelper click X Y        click chuột trái rồi trả chuột về chỗ cũ
import ApplicationServices
import Foundation

func out(_ s: String) { print(s); fflush(stdout) }

let a = Array(CommandLine.arguments.dropFirst())
guard let cmd = a.first else { out("Dùng: PhoneDeckHelper check | key COMBO | click X Y"); exit(2) }

if !AXIsProcessTrusted() {
    let opts = [kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String: true] as CFDictionary
    _ = AXIsProcessTrustedWithOptions(opts)
    out("CHƯA CÓ QUYỀN: bật PhoneDeckHelper trong System Settings > Privacy & Security > Accessibility")
    exit(3)
}

let src = CGEventSource(stateID: .hidSystemState)

// Mã phím vật lý (bàn phím ANSI/US)
let KEYS: [String: CGKeyCode] = [
    "a": 0, "s": 1, "d": 2, "f": 3, "h": 4, "g": 5, "z": 6, "x": 7, "c": 8, "v": 9,
    "b": 11, "q": 12, "w": 13, "e": 14, "r": 15, "y": 16, "t": 17, "1": 18, "2": 19,
    "3": 20, "4": 21, "6": 22, "5": 23, "=": 24, "9": 25, "7": 26, "-": 27, "8": 28,
    "0": 29, "]": 30, "o": 31, "u": 32, "[": 33, "i": 34, "p": 35, "l": 37, "j": 38,
    "'": 39, "k": 40, ";": 41, "\\": 42, ",": 43, "/": 44, "n": 45, "m": 46, ".": 47,
    "`": 50,
    "return": 36, "enter": 36, "tab": 48, "space": 49, "delete": 51, "backspace": 51,
    "esc": 53, "escape": 53, "fwddelete": 117, "home": 115, "end": 119,
    "pageup": 116, "pagedown": 121, "left": 123, "right": 124, "down": 125, "up": 126,
    "f1": 122, "f2": 120, "f3": 99, "f4": 118, "f5": 96, "f6": 97, "f7": 98, "f8": 100,
    "f9": 101, "f10": 109, "f11": 103, "f12": 111,
]
let MODS: [String: CGEventFlags] = [
    "cmd": .maskCommand, "command": .maskCommand, "shift": .maskShift,
    "opt": .maskAlternate, "option": .maskAlternate, "alt": .maskAlternate,
    "ctrl": .maskControl, "control": .maskControl,
]

switch cmd {
case "check":
    out("OK: PhoneDeckHelper đã có quyền Accessibility")

case "key":
    guard a.count >= 2 else { out("Thiếu tổ hợp phím"); exit(2) }
    let parts = a[1].lowercased().split(separator: "+").map(String.init)
    guard let keyName = parts.last, let code = KEYS[keyName] else { out("Phím không hỗ trợ: \(a[1])"); exit(2) }
    var flags: CGEventFlags = []
    for m in parts.dropLast() {
        guard let f = MODS[m] else { out("Phím bổ trợ không hợp lệ: \(m)"); exit(2) }
        flags.insert(f)
    }
    if (96...126).contains(Int(code)) && ![36, 48, 49, 51, 53].contains(Int(code)) {
        flags.insert(.maskSecondaryFn)  // phím F và mũi tên
    }
    for down in [true, false] {
        let e = CGEvent(keyboardEventSource: src, virtualKey: code, keyDown: down)
        e?.flags = flags
        e?.post(tap: .cghidEventTap)
        usleep(30_000)
    }
    out("OK")

case "click":
    guard a.count >= 3, let x = Double(a[1]), let y = Double(a[2]) else { out("Dùng: click X Y"); exit(2) }
    let p = CGPoint(x: x, y: y)
    let old = CGEvent(source: nil)?.location ?? p
    func post(_ t: CGEventType, _ at: CGPoint, _ wait: useconds_t) {
        guard let e = CGEvent(mouseEventSource: src, mouseType: t, mouseCursorPosition: at, mouseButton: .left) else { return }
        if t == .leftMouseDown || t == .leftMouseUp { e.setIntegerValueField(.mouseEventClickState, value: 1) }
        e.post(tap: .cghidEventTap)
        usleep(wait)
    }
    post(.mouseMoved, CGPoint(x: x - 3, y: y - 3), 60_000)
    post(.mouseMoved, p, 120_000)
    post(.leftMouseDown, p, 80_000)
    post(.leftMouseUp, p, 120_000)
    post(.mouseMoved, old, 10_000)
    out("OK clicked \(Int(x)),\(Int(y))")

default:
    out("Lệnh không hỗ trợ: \(cmd)"); exit(2)
}
