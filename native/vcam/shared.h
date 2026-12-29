// Gemeinsamer Speicher zwischen App (schreibt) und Kamera-DLL (liest).
// Dasselbe Layout steht in src/mittig/vcam.py, beschrieben in docs/TECHNIK.md.
#pragma once
#include <stdint.h>

#define MT_MAPPING_NAME L"Local\\MittigCam.v1"
#define MT_MAGIC 0x3147544Du // "MTG1"
#define MT_SLOTS 3
#define MT_HEADER_BYTES 4096
#define MT_MAX_WIDTH 1920
#define MT_MAX_HEIGHT 1080
#define MT_SLOT_BYTES (MT_MAX_WIDTH * MT_MAX_HEIGHT * 3 / 2) // I420
#define MT_MAPPING_BYTES (MT_HEADER_BYTES + MT_SLOTS * MT_SLOT_BYTES)

#pragma pack(push, 8)
struct MtHeader {
    volatile uint32_t magic;
    volatile uint32_t latest;     // zuletzt fertig geschriebener Puffer
    volatile uint64_t sequence;   // steigt mit jedem Bild
    volatile uint64_t writerTick; // GetTickCount64 beim letzten Bild
    volatile uint64_t readerTick; // GetTickCount64 beim letzten Abruf durch eine App
    volatile uint32_t width[MT_SLOTS];
    volatile uint32_t height[MT_SLOTS];
};
#pragma pack(pop)

static_assert(sizeof(MtHeader) == 56, "Layout muss zu vcam.py passen");
