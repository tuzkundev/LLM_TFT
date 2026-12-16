// Tro thu native: tim cua so TFT, doc chu, dieu khien chuot.
//   helper window | pos | front | ocr anh < vung.tsv | move x y | click x y | rclick x y | drag x1 y1 x2 y2
// Ma thoat 3 = nguoi dung cham chuot, 4 = TFT khong o phia truoc.
import Vision
import AppKit
import CoreImage
let BUNDLE = "com.riotgames.league.teamfighttactics"
let a = CommandLine.arguments
func die(_ c: Int32, _ m: String) -> Never { fputs(m + "\n", stderr); exit(c) }
func pos() -> CGPoint { CGEvent(source: nil)!.location }
func isFront() -> Bool { NSWorkspace.shared.frontmostApplication?.bundleIdentifier == BUNDLE }
func nap(_ s: Double) { usleep(UInt32(s * 1e6)) }
func send(_ t: CGEventType, _ p: CGPoint, _ b: CGMouseButton = .left) { CGEvent(mouseEventSource: nil, mouseType: t, mouseCursorPosition: p, mouseButton: b)!.post(tap: .cghidEventTap) }
func num(_ i: Int) -> Double { guard i < a.count, let v = Double(a[i]) else { die(2, "thieu toa do") }; return v }
func guardFront() { if !isFront() { die(4, "TFT khong o phia truoc") } }
func ocr() {
  guard let im = NSImage(contentsOfFile: a[2]), let cg = im.cgImage(forProposedRect: nil, context: nil, hints: nil) else { die(2, "khong mo duoc anh") }
  let W = CGFloat(cg.width), H = CGFloat(cg.height), ctx = CIContext(options: [.useSoftwareRenderer: true])
  let r = VNRecognizeTextRequest(); r.recognitionLevel = .accurate; r.usesLanguageCorrection = false; r.recognitionLanguages = ["vi-VT", "en-US"]
  if let s = try? r.supportedComputeStageDevices { for (k, ds) in s { if let c = ds.first(where: { if case .cpu = $0 { return true }; return false }) { r.setComputeDevice(c, for: k) } } }
  while let line = readLine() {
    let f = line.components(separatedBy: "\t"); if f.count < 5 { continue }
    let v = f[1...4].map { CGFloat(Double($0) ?? 0) }
    guard let c = cg.cropping(to: CGRect(x: v[0]*W, y: v[1]*H, width: v[2]*W, height: v[3]*H).integral) else { print(f[0] + "\t"); continue }
    let m: CGFloat = 24, up = CIImage(cgImage: c).applyingFilter("CILanczosScaleTransform", parameters: ["inputScale": max(1, 96 / CGFloat(c.height))]).applyingFilter("CIColorControls", parameters: ["inputSaturation": 0, "inputContrast": 1.3])
    let box = up.extent.insetBy(dx: -m, dy: -m), full = up.composited(over: CIImage(color: .black).cropped(to: box))
    guard let g = ctx.createCGImage(full, from: box) else { print(f[0] + "\t"); continue }
    do { try VNImageRequestHandler(cgImage: g, orientation: .up).perform([r]) } catch { die(5, "Vision loi: \(error)") }
    print(f[0] + "\t" + (r.results ?? []).sorted { $0.boundingBox.minX < $1.boundingBox.minX }.map { $0.topCandidates(1)[0].string }.joined(separator: " "))
  }
}
switch a.count > 1 ? a[1] : "" {
case "window":
  guard let app = NSRunningApplication.runningApplications(withBundleIdentifier: BUNDLE).first else { die(1, "TFT chua mo") }
  let l = CGWindowListCopyWindowInfo([.optionAll, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]] ?? []
  let w = l.filter { ($0[kCGWindowOwnerPID as String] as? pid_t) == app.processIdentifier && ($0[kCGWindowLayer as String] as? Int) == 0 }
    .compactMap { d -> (Int, CGRect)? in guard let n = d[kCGWindowNumber as String] as? Int, let b = d[kCGWindowBounds as String], let r = CGRect(dictionaryRepresentation: b as! CFDictionary) else { return nil }; return (n, r) }
    .max { $0.1.width * $0.1.height < $1.1.width * $1.1.height }
  guard let (n, r) = w else { die(1, "khong thay cua so TFT") }
  print(n, Int(r.minX), Int(r.minY), Int(r.width), Int(r.height))
case "pos": print(pos().x, pos().y)
case "front": print(isFront() ? 1 : 0)
case "perm": print(AXIsProcessTrusted() ? 1 : 0, CGPreflightScreenCaptureAccess() ? 1 : 0)
case "ocr": ocr()
case "move": guardFront(); send(.mouseMoved, CGPoint(x: num(2), y: num(3)))
case "click", "rclick":
  guardFront(); let p = CGPoint(x: num(2), y: num(3)), R = a[1] == "rclick"
  send(.mouseMoved, p); nap(0.15); send(R ? .rightMouseDown : .leftMouseDown, p, R ? .right : .left); nap(0.08); send(R ? .rightMouseUp : .leftMouseUp, p, R ? .right : .left)
case "drag":
  guardFront(); let p = CGPoint(x: num(2), y: num(3)), q = CGPoint(x: num(4), y: num(5))
  send(.mouseMoved, p); nap(0.3); send(.leftMouseDown, p); nap(0.4)
  var last = p
  for i in 1...12 {
    let c = pos(); if hypot(c.x - last.x, c.y - last.y) > 12 { send(.leftMouseUp, c); die(3, "nguoi dung cham chuot") }
    let t = Double(i) / 12; last = CGPoint(x: p.x + (q.x - p.x) * t, y: p.y + (q.y - p.y) * t); send(.leftMouseDragged, last); nap(0.05)
  }
  nap(0.3); send(.leftMouseUp, q)
default: die(2, "lenh khong hop le")
}
