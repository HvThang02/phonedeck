// click X Y : click chuột trái tại toạ độ màn hình (điểm, gốc trên-trái), rồi trả chuột về chỗ cũ
import ApplicationServices
import Foundation

let a = CommandLine.arguments
let checkOnly = a.count >= 2 && a[1] == "check"
guard checkOnly || (a.count >= 3 && Double(a[1]) != nil && Double(a[2]) != nil) else {
    print("Dùng: PhoneDeckClick X Y | check"); exit(2)
}
if !AXIsProcessTrusted() {
    // Hiện hộp thoại của macOS và tự thêm PhoneDeckClick vào danh sách Accessibility
    let opts = [kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String: true] as CFDictionary
    _ = AXIsProcessTrustedWithOptions(opts)
    print("CHƯA CÓ QUYỀN: bật PhoneDeckClick trong System Settings > Privacy & Security > Accessibility")
    exit(3)
}
if checkOnly { print("OK: PhoneDeckClick đã có quyền Accessibility"); exit(0) }
let x = Double(a[1])!, y = Double(a[2])!
let p = CGPoint(x: x, y: y)
let src = CGEventSource(stateID: .hidSystemState)
let old = CGEvent(source: nil)?.location ?? p

func post(_ t: CGEventType, _ at: CGPoint, wait: useconds_t) {
    guard let e = CGEvent(mouseEventSource: src, mouseType: t, mouseCursorPosition: at, mouseButton: .left) else { return }
    if t == .leftMouseDown || t == .leftMouseUp { e.setIntegerValueField(.mouseEventClickState, value: 1) }
    e.post(tap: .cghidEventTap)
    usleep(wait)
}
// Rê chuột tới nút, dừng một chút như người thật, rồi nhấn - nhả
post(.mouseMoved, CGPoint(x: x - 3, y: y - 3), wait: 80_000)
post(.mouseMoved, p, wait: 150_000)
post(.leftMouseDown, p, wait: 90_000)
post(.leftMouseUp, p, wait: 150_000)
post(.mouseMoved, old, wait: 10_000)
print("clicked \(Int(x)),\(Int(y)) trusted=\(AXIsProcessTrusted())")
