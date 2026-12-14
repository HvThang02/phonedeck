// click X Y : click chuột trái thật tại toạ độ màn hình (điểm, gốc trên-trái), rồi trả chuột về chỗ cũ
import CoreGraphics
import Foundation

let a = CommandLine.arguments
guard a.count >= 3, let x = Double(a[1]), let y = Double(a[2]) else {
    print("Dùng: click X Y"); exit(2)
}
let p = CGPoint(x: x, y: y)
let old = CGEvent(source: nil)?.location ?? p
func post(_ t: CGEventType, _ at: CGPoint) {
    CGEvent(mouseEventSource: nil, mouseType: t, mouseCursorPosition: at, mouseButton: .left)?.post(tap: .cghidEventTap)
    usleep(40_000)
}
post(.mouseMoved, p)
post(.leftMouseDown, p)
post(.leftMouseUp, p)
post(.mouseMoved, old)
