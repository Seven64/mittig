// Bindeglied zu macOS: Kamerazugriff, Kameraliste und Ausgabe an die virtuelle Kamera von OBS Studio.
// Gegenstück in Python: src/mittig/vcam_macos.py, beschrieben in docs/TECHNIK.md.
#import <AVFoundation/AVFoundation.h>
#import <CoreMedia/CoreMedia.h>
#import <CoreMediaIO/CMIOHardware.h>
#import <CoreVideo/CoreVideo.h>
#import <Foundation/Foundation.h>

#include <string.h>
#include <vector>

#define MITTIG_API extern "C" __attribute__((visibility("default")))

static NSString *const kCameraName = @"OBS Virtual Camera";

struct MtCamera {
    CMIODeviceID device = 0;
    CMIOStreamID stream = 0;
    CMSimpleQueueRef queue = nullptr;
    CVPixelBufferPoolRef pool = nullptr;
    CMVideoFormatDescriptionRef format = nullptr;
    int width = 0, height = 0;
    bool running = false;
};

static std::vector<CMIOObjectID> objectList(CMIOObjectID owner, CMIOObjectPropertySelector selector) {
    CMIOObjectPropertyAddress address = {selector, kCMIOObjectPropertyScopeGlobal, kCMIOObjectPropertyElementMain};
    UInt32 size = 0, used = 0;
    if (CMIOObjectGetPropertyDataSize(owner, &address, 0, nullptr, &size) != noErr || !size) return {};
    std::vector<CMIOObjectID> list(size / sizeof(CMIOObjectID));
    if (CMIOObjectGetPropertyData(owner, &address, 0, nullptr, size, &used, list.data()) != noErr) return {};
    list.resize(used / sizeof(CMIOObjectID));
    return list;
}

// Die Kamera von OBS hat zwei Datenströme: Der erste geht an die Video-Apps, der zweite nimmt Bilder an.
static bool findCamera(CMIODeviceID &device, CMIOStreamID &sink) {
    for (CMIOObjectID candidate : objectList(kCMIOObjectSystemObject, kCMIOHardwarePropertyDevices)) {
        CMIOObjectPropertyAddress address = {kCMIOObjectPropertyName, kCMIOObjectPropertyScopeGlobal,
                                             kCMIOObjectPropertyElementMain};
        CFStringRef name = nullptr;
        UInt32 used = 0;
        if (CMIOObjectGetPropertyData(candidate, &address, 0, nullptr, sizeof(name), &used, &name) != noErr || !name)
            continue;
        if (![(__bridge_transfer NSString *)name isEqualToString:kCameraName]) continue;
        std::vector<CMIOObjectID> streams = objectList(candidate, kCMIODevicePropertyStreams);
        if (streams.size() < 2) continue;
        device = candidate;
        sink = streams[1];
        return true;
    }
    return false;
}

// 0 = noch nicht entschieden (macOS fragt jetzt nach), 1 = gesperrt, 2 = abgelehnt, 3 = erlaubt
MITTIG_API int MtCameraAccess(void) {
    @autoreleasepool {
        AVAuthorizationStatus status = [AVCaptureDevice authorizationStatusForMediaType:AVMediaTypeVideo];
        static dispatch_once_t once;
        if (status == AVAuthorizationStatusNotDetermined)
            dispatch_once(&once, ^{
                [AVCaptureDevice requestAccessForMediaType:AVMediaTypeVideo completionHandler:^(BOOL) {}];
            });
        return (int)status;
    }
}

// Eine Zeile je Kamera: Name, Tabulator, Kennung. Die Reihenfolge ist die von OpenCV (cap_avfoundation_mac.mm),
// die Zeilennummer also der Index für cv2.VideoCapture. Rückgabe: Anzahl oder -1, wenn der Puffer nicht reicht.
MITTIG_API int MtListCameras(char *buffer, int size) {
    @autoreleasepool {
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wdeprecated-declarations"
        NSArray<AVCaptureDevice *> *devices = [[AVCaptureDevice devicesWithMediaType:AVMediaTypeVideo]
            arrayByAddingObjectsFromArray:[AVCaptureDevice devicesWithMediaType:AVMediaTypeMuxed]];
#pragma clang diagnostic pop
        devices = [devices sortedArrayUsingComparator:^NSComparisonResult(AVCaptureDevice *a, AVCaptureDevice *b) {
            return [a.uniqueID compare:b.uniqueID];
        }];
        NSCharacterSet *breaks = [NSCharacterSet characterSetWithCharactersInString:@"\t\r\n"];
        NSMutableString *text = [NSMutableString string];
        for (AVCaptureDevice *device in devices) {
            NSString *name = [[device.localizedName componentsSeparatedByCharactersInSet:breaks]
                componentsJoinedByString:@" "];
            [text appendFormat:@"%@\t%@\n", name, device.uniqueID];
        }
        return [text getCString:buffer maxLength:(NSUInteger)size encoding:NSUTF8StringEncoding]
                   ? (int)devices.count
                   : -1;
    }
}

MITTIG_API bool MtCameraAvailable(void) {
    @autoreleasepool {
        CMIODeviceID device;
        CMIOStreamID sink;
        return findCamera(device, sink);
    }
}

MITTIG_API void MtClose(MtCamera *camera) {
    if (!camera) return;
    if (camera->running) CMIODeviceStopStream(camera->device, camera->stream);
    if (camera->queue) CFRelease(camera->queue);
    if (camera->format) CFRelease(camera->format);
    if (camera->pool) CVPixelBufferPoolRelease(camera->pool);
    delete camera;
}

MITTIG_API MtCamera *MtOpen(int width, int height) {
    @autoreleasepool {
        MtCamera *camera = new MtCamera;
        camera->width = width;
        camera->height = height;
        NSDictionary *attributes = @{
            (id)kCVPixelBufferPixelFormatTypeKey : @(kCVPixelFormatType_32BGRA),
            (id)kCVPixelBufferWidthKey : @(width),
            (id)kCVPixelBufferHeightKey : @(height),
            (id)kCVPixelBufferIOSurfacePropertiesKey : @{},
        };
        bool ok = findCamera(camera->device, camera->stream) &&
                  CVPixelBufferPoolCreate(nullptr, nullptr, (__bridge CFDictionaryRef)attributes, &camera->pool) ==
                      kCVReturnSuccess &&
                  CMVideoFormatDescriptionCreate(nullptr, kCVPixelFormatType_32BGRA, width, height, nullptr,
                                                 &camera->format) == noErr &&
                  CMIOStreamCopyBufferQueue(
                      camera->stream, [](CMIOStreamID, void *, void *) {}, nullptr, &camera->queue) == noErr &&
                  camera->queue;
        if (ok) camera->running = ok = CMIODeviceStartStream(camera->device, camera->stream) == noErr;
        if (ok) return camera;
        MtClose(camera);
        return nullptr;
    }
}

// BGRA-Bild in der Größe aus MtOpen. 1 = gesendet, 0 = Warteschlange noch voll, -1 = Fehler
MITTIG_API int MtSend(MtCamera *camera, const uint8_t *pixels, int stride) {
    @autoreleasepool {
        if (CMSimpleQueueGetCount(camera->queue) >= CMSimpleQueueGetCapacity(camera->queue)) return 0;
        CVPixelBufferRef image = nullptr;
        if (CVPixelBufferPoolCreatePixelBuffer(nullptr, camera->pool, &image) != kCVReturnSuccess) return -1;
        if (CVPixelBufferLockBaseAddress(image, 0) != kCVReturnSuccess) {
            CVPixelBufferRelease(image);
            return -1;
        }
        uint8_t *target = (uint8_t *)CVPixelBufferGetBaseAddress(image);
        size_t targetStride = CVPixelBufferGetBytesPerRow(image);
        for (int y = 0; y < camera->height; y++)
            memcpy(target + y * targetStride, pixels + (size_t)y * stride, (size_t)camera->width * 4);
        CVPixelBufferUnlockBaseAddress(image, 0);

        CMSampleTimingInfo timing = {kCMTimeInvalid, CMClockGetTime(CMClockGetHostTimeClock()), kCMTimeInvalid};
        CMSampleBufferRef sample = nullptr;
        OSStatus status = CMSampleBufferCreateReadyWithImageBuffer(nullptr, image, camera->format, &timing, &sample);
        CVPixelBufferRelease(image);
        if (status != noErr) return -1;
        // Bei Erfolg gibt der Empfänger das Bild frei.
        if (CMSimpleQueueEnqueue(camera->queue, sample) == noErr) return 1;
        CFRelease(sample);
        return 0;
    }
}
