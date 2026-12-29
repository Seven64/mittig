// Bildquelle der Kamera: liest I420 aus dem gemeinsamen Speicher, skaliert auf die
// ausgehandelte Größe und packt in das Format der abrufenden App.
#pragma once
#include <windows.h>
#include <stdlib.h>
#include <string.h>

#include "shared.h"

enum class Pixel { NV12, YUY2, RGB24 };

struct Planar { // I420 ohne Zeilenabstand
    uint8_t* data = nullptr;
    int w = 0, h = 0;
    size_t cap = 0;

    ~Planar() { free(data); }
    bool resize(int nw, int nh) {
        size_t need = (size_t)nw * nh * 3 / 2;
        if (need > cap) {
            uint8_t* p = (uint8_t*)realloc(data, need);
            if (!p) return false;
            data = p;
            cap = need;
        }
        w = nw;
        h = nh;
        return true;
    }
    uint8_t* y() const { return data; }
    uint8_t* u() const { return data + (size_t)w * h; }
    uint8_t* v() const { return data + (size_t)w * h * 5 / 4; }
};

// Bilinear, mit mittigem Zuschnitt auf das Zielformat (z. B. 16:9 nach 4:3).
inline void scalePlane(const uint8_t* src, int sw, int sh, int cx, int cy, int cw, int ch,
                       uint8_t* dst, int dw, int dh) {
    const int64_t stepX = ((int64_t)cw << 16) / dw, stepY = ((int64_t)ch << 16) / dh;
    for (int y = 0; y < dh; y++) {
        int64_t fy = ((int64_t)cy << 16) + y * stepY + stepY / 2 - 32768;
        if (fy < 0) fy = 0;
        int y0 = (int)(fy >> 16), wy = (int)((fy >> 8) & 255);
        if (y0 > sh - 1) y0 = sh - 1;
        int y1 = y0 + 1 < sh ? y0 + 1 : y0;
        const uint8_t *a = src + (size_t)y0 * sw, *b = src + (size_t)y1 * sw;
        uint8_t* out = dst + (size_t)y * dw;
        int64_t fx = ((int64_t)cx << 16) + stepX / 2 - 32768;
        for (int x = 0; x < dw; x++, fx += stepX) {
            int64_t f = fx < 0 ? 0 : fx;
            int x0 = (int)(f >> 16), wx = (int)((f >> 8) & 255);
            if (x0 > sw - 1) x0 = sw - 1;
            int x1 = x0 + 1 < sw ? x0 + 1 : x0;
            int top = a[x0] * (256 - wx) + a[x1] * wx;
            int bottom = b[x0] * (256 - wx) + b[x1] * wx;
            out[x] = (uint8_t)((top * (256 - wy) + bottom * wy + 32768) >> 16);
        }
    }
}

inline bool scaleTo(const Planar& s, Planar& d, int w, int h) {
    if (!d.resize(w, h)) return false;
    if (s.w == w && s.h == h) {
        memcpy(d.data, s.data, (size_t)w * h * 3 / 2);
        return true;
    }
    int cw = s.w, ch = s.h;
    if ((int64_t)s.w * h > (int64_t)w * s.h) cw = (int)((int64_t)s.h * w / h) & ~1;
    else ch = (int)((int64_t)s.w * h / w) & ~1;
    int cx = ((s.w - cw) / 2) & ~1, cy = ((s.h - ch) / 2) & ~1;
    scalePlane(s.y(), s.w, s.h, cx, cy, cw, ch, d.y(), w, h);
    scalePlane(s.u(), s.w / 2, s.h / 2, cx / 2, cy / 2, cw / 2, ch / 2, d.u(), w / 2, h / 2);
    scalePlane(s.v(), s.w / 2, s.h / 2, cx / 2, cy / 2, cw / 2, ch / 2, d.v(), w / 2, h / 2);
    return true;
}

inline uint8_t clamp8(int v) { return (uint8_t)(v < 0 ? 0 : v > 255 ? 255 : v); }

// stride: Zeilenabstand in Pixeln (NV12, YUY2) bzw. Byte (RGB24)
inline void pack(const Planar& s, Pixel fmt, uint8_t* out, int stride, bool bottomUp) {
    const int w = s.w, h = s.h;
    if (fmt == Pixel::NV12) {
        for (int y = 0; y < h; y++) memcpy(out + (size_t)y * stride, s.y() + (size_t)y * w, w);
        uint8_t* uv = out + (size_t)stride * h;
        for (int y = 0; y < h / 2; y++) {
            const uint8_t *u = s.u() + (size_t)y * (w / 2), *v = s.v() + (size_t)y * (w / 2);
            uint8_t* o = uv + (size_t)y * stride;
            for (int x = 0; x < w / 2; x++) o[2 * x] = u[x], o[2 * x + 1] = v[x];
        }
        return;
    }
    for (int y = 0; y < h; y++) {
        const uint8_t* l = s.y() + (size_t)y * w;
        const uint8_t *u = s.u() + (size_t)(y / 2) * (w / 2), *v = s.v() + (size_t)(y / 2) * (w / 2);
        if (fmt == Pixel::YUY2) {
            uint8_t* o = out + (size_t)y * stride * 2;
            for (int x = 0; x < w / 2; x++, o += 4) o[0] = l[2 * x], o[1] = u[x], o[2] = l[2 * x + 1], o[3] = v[x];
        } else {
            uint8_t* o = out + (size_t)(bottomUp ? h - 1 - y : y) * stride;
            for (int x = 0; x < w; x++, o += 3) { // BT.601, eingeschränkter Bereich
                int c = 298 * (l[x] - 16) + 128, d = u[x / 2] - 128, e = v[x / 2] - 128;
                o[0] = clamp8((c + 516 * d) >> 8);
                o[1] = clamp8((c - 100 * d - 208 * e) >> 8);
                o[2] = clamp8((c + 409 * e) >> 8);
            }
        }
    }
}

// Bild, solange die App nicht läuft.
inline bool drawStandby(Planar& out) {
    const int w = 1280, h = 720;
    if (!out.resize(w, h)) return false;
    BITMAPINFO bi = {};
    bi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bi.bmiHeader.biWidth = w;
    bi.bmiHeader.biHeight = -h;
    bi.bmiHeader.biPlanes = 1;
    bi.bmiHeader.biBitCount = 32;
    uint8_t* px = nullptr;
    HDC dc = CreateCompatibleDC(nullptr);
    HBITMAP bmp = dc ? CreateDIBSection(dc, &bi, DIB_RGB_COLORS, (void**)&px, nullptr, 0) : nullptr;
    if (!bmp) {
        if (dc) DeleteDC(dc);
        memset(out.y(), 16, (size_t)w * h);
        memset(out.u(), 128, (size_t)w * h / 2);
        return true;
    }
    HGDIOBJ oldBmp = SelectObject(dc, bmp);
    RECT all = {0, 0, w, h};
    HBRUSH ground = CreateSolidBrush(RGB(10, 10, 10));
    FillRect(dc, &all, ground);
    DeleteObject(ground);

    SetBkMode(dc, TRANSPARENT);
    auto text = [&](const wchar_t* s, int y, int size, int weight, COLORREF color) {
        HFONT f = CreateFontW(-size, 0, 0, 0, weight, 0, 0, 0, DEFAULT_CHARSET, 0, 0, ANTIALIASED_QUALITY, 0, L"Segoe UI");
        HGDIOBJ old = SelectObject(dc, f);
        SetTextColor(dc, color);
        RECT r = {0, y, w, y + size * 2};
        DrawTextW(dc, s, -1, &r, DT_CENTER | DT_SINGLELINE | DT_NOPREFIX);
        DeleteObject(SelectObject(dc, old));
    };
    text(L"Mittig", 260, 84, FW_BOLD, RGB(255, 255, 255));
    text(L"Kein Bild. Bitte die App \x201EMittig\x201C starten.", 380, 28, FW_NORMAL, RGB(168, 168, 164));
    GdiFlush();

    for (int y = 0; y < h; y++)
        for (int x = 0; x < w; x++) {
            const uint8_t* p = px + ((size_t)y * w + x) * 4;
            out.y()[(size_t)y * w + x] = (uint8_t)(((66 * p[2] + 129 * p[1] + 25 * p[0] + 128) >> 8) + 16);
        }
    memset(out.u(), 128, (size_t)w * h / 2); // das Bild ist grau
    SelectObject(dc, oldBmp);
    DeleteObject(bmp);
    DeleteDC(dc);
    return true;
}

class FrameSource {
    HANDLE mapping_ = nullptr;
    uint8_t* view_ = nullptr;
    ULONGLONG lastTry_ = 0;
    Planar raw_, scaled_, standby_;

    void open() {
        ULONGLONG now = GetTickCount64();
        if (view_ || (lastTry_ && now - lastTry_ < 500)) return;
        lastTry_ = now;
        mapping_ = OpenFileMappingW(FILE_MAP_READ | FILE_MAP_WRITE, FALSE, MT_MAPPING_NAME);
        if (!mapping_) return;
        view_ = (uint8_t*)MapViewOfFile(mapping_, FILE_MAP_READ | FILE_MAP_WRITE, 0, 0, MT_MAPPING_BYTES);
        if (!view_) close();
    }
    void close() {
        if (view_) UnmapViewOfFile(view_);
        if (mapping_) CloseHandle(mapping_);
        view_ = nullptr;
        mapping_ = nullptr;
    }
    bool readShared() {
        open();
        if (!view_) return false;
        MtHeader* h = (MtHeader*)view_;
        ULONGLONG now = GetTickCount64();
        h->readerTick = now;
        if (h->magic != MT_MAGIC || now - h->writerTick > 2000) return false;
        for (int attempt = 0; attempt < 3; attempt++) {
            uint64_t before = h->sequence;
            uint32_t slot = h->latest;
            if (slot >= MT_SLOTS) return false;
            int w = (int)h->width[slot], ht = (int)h->height[slot];
            if (w < 16 || ht < 16 || w > MT_MAX_WIDTH || ht > MT_MAX_HEIGHT || (w & 1) || (ht & 1)) return false;
            if (!raw_.resize(w, ht)) return false;
            memcpy(raw_.data, view_ + MT_HEADER_BYTES + (size_t)slot * MT_SLOT_BYTES, (size_t)w * ht * 3 / 2);
            // Bei drei Puffern wird der gelesene erst nach zwei weiteren Bildern überschrieben.
            if (h->sequence - before < 2) return true;
        }
        return true;
    }

public:
    ~FrameSource() { close(); }

    // Größe, in der die App gerade sendet; false ohne laufende App
    static bool activeSize(int& w, int& h) {
        FrameSource s;
        s.open();
        if (!s.view_) return false;
        MtHeader* hd = (MtHeader*)s.view_;
        uint32_t slot = hd->latest;
        if (hd->magic != MT_MAGIC || slot >= MT_SLOTS || GetTickCount64() - hd->writerTick > 2000) return false;
        w = (int)hd->width[slot];
        h = (int)hd->height[slot];
        return true;
    }

    void fill(Pixel fmt, uint8_t* out, int w, int h, int stride, bool bottomUp) {
        const Planar* src = &raw_;
        if (!readShared()) {
            if (!standby_.data && !drawStandby(standby_)) return;
            src = &standby_;
        }
        if (scaleTo(*src, scaled_, w, h)) pack(scaled_, fmt, out, stride, bottomUp);
    }
};
