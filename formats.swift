// 印证 · 只读 WebP / HEIC / HEIF 检查。仅经内存流向本地进程返回结果。
import Foundation
import CoreGraphics
import ImageIO

func stop(_ reason: String) -> Never {
    FileHandle.standardError.write(Data(("YZ:" + reason + "\n").utf8))
    exit(2)
}

let input = FileHandle.standardInput.readDataToEndOfFile()
guard !input.isEmpty, input.count <= 20 * 1024 * 1024,
      let src = CGImageSourceCreateWithData(input as CFData, nil),
      let typeID = CGImageSourceGetType(src) as String?,
      ["public.heic", "public.heif", "org.webmproject.webp"].contains(typeID),
      CGImageSourceGetStatus(src) == .statusComplete
else { stop("无法完整解码此 WebP 或 HEIF 容器") }
guard CGImageSourceGetCount(src) == 1, CGImageSourceGetPrimaryImageIndex(src) == 0
else { stop("暂不支持动态图或多主图，请单独检查原件") }
guard let properties = CGImageSourceCopyPropertiesAtIndex(src, 0, nil) as? [CFString:Any],
      let w = properties[kCGImagePropertyPixelWidth] as? Int,
      let h = properties[kCGImagePropertyPixelHeight] as? Int,
      w > 0, h > 0, w <= 16000, h <= 16000, w*h <= 42_000_000
else { stop("图像尺寸异常或超出 4200 万像素及单边 16000 像素上限") }

let orientation = properties[kCGImagePropertyOrientation] as? Int ?? 1
let preview = CommandLine.arguments.last == "preview"
let opts: [CFString:Any] = [
    kCGImageSourceCreateThumbnailFromImageAlways: true,
    kCGImageSourceCreateThumbnailWithTransform: true,
    kCGImageSourceShouldCacheImmediately: true,
    kCGImageSourceThumbnailMaxPixelSize: min(preview ? 2560 : 192, max(w,h))
]
guard let image = CGImageSourceCreateThumbnailAtIndex(src, 0, opts as CFDictionary),
      CGImageSourceGetStatusAtIndex(src,0) == .statusComplete
else { stop("本机无法读取完整图像，未检查标识") }
if preview {
    // 透明像素使用中灰底，保留整幅画面及边角，不裁切、不改变原文件。
    let rect = CGRect(x:0, y:0, width:image.width, height:image.height)
    guard let canvas = CGContext(data:nil, width:image.width, height:image.height,
                                 bitsPerComponent:8, bytesPerRow:0,
                                 space:CGColorSpaceCreateDeviceRGB(),
                                 bitmapInfo:CGImageAlphaInfo.noneSkipLast.rawValue)
    else { stop("无法生成检查预览") }
    canvas.setFillColor(gray:0.5, alpha:1)
    canvas.fill(rect)
    canvas.draw(image,in:rect)
    let bytes = NSMutableData()
    guard let final = canvas.makeImage(),
          let dest = CGImageDestinationCreateWithData(bytes, "public.jpeg" as CFString, 1, nil)
    else { stop("无法生成检查预览") }
    let options:[CFString:Any] = [kCGImageDestinationLossyCompressionQuality:0.96,
        kCGImagePropertyTIFFDictionary:[kCGImagePropertyTIFFImageDescription:"YZ-INSPECTION-PREVIEW ONLY"]]
    CGImageDestinationAddImage(dest, final, options as CFDictionary)
    guard CGImageDestinationFinalize(dest) else { stop("无法生成检查预览") }
    FileHandle.standardOutput.write(bytes as Data)
} else {
    var result:[String:Any] = ["width":w, "height":h, "orientation":orientation, "type":typeID]
    if let exif = properties[kCGImagePropertyExifDictionary] as? [CFString:Any] {
        if let text = exif[kCGImagePropertyExifUserComment] as? String, text.utf8.count <= 65536 {
            result["comment"] = text
        }
    }
    if let metadata = CGImageSourceCopyMetadataAtIndex(src,0,nil) {
        if let xmp = CGImageMetadataCreateXMPData(metadata,nil) as Data?, xmp.count <= 1048576 {
            result["xmp"] = xmp.base64EncodedString()
        }
    }
    guard let output = try? JSONSerialization.data(withJSONObject:result) else { stop("读取信息失败") }
    FileHandle.standardOutput.write(output)
}
