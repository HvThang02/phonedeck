// click X Y : click chuột trái tại toạ độ màn hình (điểm, gốc trên-trái), rồi trả chuột về chỗ cũ
import ApplicationServices
import Foundation

let a = CommandLine.arguments
guard a.count >= 3, let x = Double(a[1]), let y = Double(a[2]) else {
    print("Dùng: click X Y"); exit(2)
}
if !AXIsProcessTrusted() {
    FileHandle.standardError.write("CẢNH BÁO: tiến trình chưa có quyền Accessibility, macOS có thể bỏ qua cú click\n".data(using: .utf8)!)
}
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
