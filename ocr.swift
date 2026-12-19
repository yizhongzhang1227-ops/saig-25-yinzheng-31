// 印证 · macOS 13+ • Vision OCR revision 3. No network or changes to the file.
import Foundation
import CoreGraphics
import ImageIO
import Vision

struct Line: Encodable {
    let text: String
    let box: [Double]  // top-left origin, normalized to the oriented image
    let confidence: Float
}

enum Failure: Error { case image, dimensions, os }

func readImage(_ file: String) throws -> CGImage {
    guard let source = CGImageSourceCreateWithURL(URL(fileURLWithPath: file) as CFURL, nil),
          let info = CGImageSourceCopyPropertiesAtIndex(source, 0, nil) as? [CFString: Any],
          let w = info[kCGImagePropertyPixelWidth] as? Int,
          let h = info[kCGImagePropertyPixelHeight] as? Int else { throw Failure.image }
    guard w >= 1, h >= 1, w <= 32768, h <= 32768, w * h <= 80_000_000 else { throw Failure.dimensions }
    let options: [CFString: Any] = [
        kCGImageSourceCreateThumbnailFromImageAlways: true,
        kCGImageSourceCreateThumbnailWithTransform: true,
        kCGImageSourceThumbnailMaxPixelSize: 4800,
        kCGImageSourceShouldCacheImmediately: true
    ]
    guard let image = CGImageSourceCreateThumbnailAtIndex(source, 0, options as CFDictionary) else {
        throw Failure.image
    }
    return image
}

@available(macOS 13.0, *)
func recognize(_ image: CGImage, _ roi: CGRect, _ turn: CGImagePropertyOrientation = .up) throws -> [Line] {
    let req = VNRecognizeTextRequest()
    req.revision = VNRecognizeTextRequestRevision3
    req.recognitionLevel = .accurate
    req.recognitionLanguages = ["zh-Hans", "zh-Hant", "en-US"]
    req.usesLanguageCorrection = false
    req.minimumTextHeight = 0.002
    try VNImageRequestHandler(cgImage: image, orientation: turn).perform([req])
    return (req.results ?? []).compactMap { observation in
        guard let item = observation.topCandidates(1).first else { return nil }
        let b = observation.boundingBox.intersection(CGRect(x: 0, y: 0, width: 1, height: 1))
        if b.isNull || b.isEmpty { return nil }
        // Map Vision's lower-left rotated coordinates back to the displayed original.
        let x = b.minX, y = 1-b.maxY, w = b.width, h = b.height
        let region: (Double,Double,Double,Double)
        switch turn {
        case .right: region = (y, max(0, 1-x-w), h, w)
        case .left: region = (max(0, 1-y-h), x, h, w)
        case .down: region = (max(0, 1-x-w), max(0, 1-y-h), w, h)
        default: region = (x,y,w,h)
        }
        return Line(text: item.string,
                    box: [roi.minX + region.0 * roi.width, roi.minY + region.1 * roi.height,
                          region.2 * roi.width, region.3 * roi.height],
                    confidence: item.confidence)
    }
}

// A second look at the margins. Upsampling small glyphs here does not enlarge the entire image.
func enhanced(_ image: CGImage, local: Bool = false) -> CGImage? {
    let scale = min(local ? 4.0 : 3.0, 2400.0 / Double(max(image.width, image.height)))
    let w = max(1, Int(Double(image.width)*scale)), h = max(1, Int(Double(image.height)*scale))
    guard let ctx = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8,
                              bytesPerRow: w, space: CGColorSpaceCreateDeviceGray(),
                              bitmapInfo: CGImageAlphaInfo.none.rawValue),
          let pixels = ctx.data?.assumingMemoryBound(to: UInt8.self) else { return nil }
    ctx.interpolationQuality = .high
    ctx.draw(image, in: CGRect(x: 0, y: 0, width: w, height: h))
    if local {
        // Local mean subtraction lifts faint strokes on gradients. Keep the original
        // OCR pass too, since this branch also emphasizes compression artifacts.
        let stride = w+1
        var sum = [Int32](repeating: 0, count: stride*(h+1))
        for row in 0..<h {
            var run: Int32 = 0
            for col in 0..<w {
                run += Int32(pixels[row*w+col])
                sum[(row+1)*stride+col+1] = sum[row*stride+col+1]+run
            }
        }
        for row in 0..<h {
            let y1 = max(0,row-14), y2 = min(h,row+15)
            for col in 0..<w {
                let x1 = max(0,col-14), x2 = min(w,col+15)
                let value = sum[y2*stride+x2] - sum[y1*stride+x2]
                    - sum[y2*stride+x1] + sum[y1*stride+x1]
                let mean = Int(value)/((x2-x1)*(y2-y1))
                let index = row*w+col
                pixels[index] = UInt8(clamping: 128 + (Int(pixels[index])-mean)*5)
            }
        }
        return ctx.makeImage()
    }
    let lut = (0...255).map { UInt8(clamping: ($0 - 127) * 6 / 5 + 127) }
    for i in 0..<(w*h) { pixels[i] = lut[Int(pixels[i])] }
    return ctx.makeImage()
}

@available(macOS 13.0, *)
func process(_ path: String) throws -> [Line] {
    let image = try readImage(path)
    var lines = try recognize(image, CGRect(x: 0, y: 0, width: 1, height: 1))
    let w = image.width, h = image.height
    guard w >= 120, h >= 120 else { return lines }
    let stripe = max(60, Int(ceil(Double(h)*0.21)))
    for top in [0, h - stripe] {
        let rect = CGRect(x: 0, y: top, width: w, height: stripe)
        let roi = CGRect(x: 0, y: Double(top)/Double(h), width: 1, height: Double(stripe)/Double(h))
        guard let crop = image.cropping(to: rect), let band = enhanced(crop) else { continue }
        lines += try recognize(band, roi)
        if let local = enhanced(crop, local: true) {
            lines += (try? recognize(local, roi)) ?? []
        }
    }
    // ImageIO already accounted for EXIF. These are physical rotations of
    // lettering within the image, not a second interpretation of EXIF.
    func hasDeclaration() -> Bool {
        lines.contains {
            $0.text.range(of: "(ai|al|人工智能)[ ]*(生成|合成|generated)",
                          options: [.regularExpression, .caseInsensitive]) != nil
        }
    }
    // Vision downsamples full-width strips. A tighter tile increases the
    // relative size of small print without enlarging a multi-megapixel photo.
    if max(h,w) >= 750 && !hasDeclaration() {
        let dx = min(920, max(200, w/3)), dy = min(430, max(140, h/8))
        if dx <= w && dy <= h {
            for (x,y) in [(0,0), (w-dx,0), (0,h-dy), (w-dx,h-dy)] {
                let rect = CGRect(x:x, y:y, width:dx, height:dy)
                let roi = CGRect(x:Double(x)/Double(w), y:Double(y)/Double(h),
                                 width:Double(dx)/Double(w), height:Double(dy)/Double(h))
                guard let crop = image.cropping(to:rect),
                      let tile = enhanced(crop,local:true) else { continue }
                let hits = (try? recognize(tile,roi)) ?? []
                // Exclude fragments cut by a tile's internal edges so a negation
                // or a course title cannot turn into a disclosure by cropping.
                lines += hits.filter { line in
                    let b = line.box
                    return (x == 0 || b[0] > roi.minX + 0.003)
                        && (x != 0 || b[0]+b[2] < roi.maxX - 0.003)
                }
            }
        }
    }
    let whole = CGRect(x: 0, y: 0, width: 1, height: 1)
    if !hasDeclaration() {
        for turn: CGImagePropertyOrientation in [.left, .right, .down] {
            lines += (try? recognize(image, whole, turn)) ?? []
        }
    }
    return lines
}

do {
    guard CommandLine.arguments.count == 2 else { throw Failure.image }
    if #available(macOS 13.0, *) {
        let result = try process(CommandLine.arguments[1])
        FileHandle.standardOutput.write(try JSONEncoder().encode(result))
    } else { throw Failure.os }
} catch {
    FileHandle.standardError.write(Data("Vision OCR failed: \(error)\n".utf8))
    exit(1)
}
