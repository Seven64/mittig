// "Mittig Camera": virtuelle Kamera als DirectShow-Quellfilter.
//
// Eine Video-App lädt diese DLL in ihren Prozess, sobald sie die Kamera öffnet. Der Filter
// holt die Bilder aus dem gemeinsamen Speicher, den die Mittig-App füllt.
// Registriert wird nur für den angemeldeten Benutzer (HKCU), Adminrechte sind nicht nötig.
#define INITGUID
#include <windows.h>
#include <dshow.h>
#include <dvdmedia.h>
#include <ks.h>
#include <ksmedia.h>
#include <process.h>
#include <new>

#include "image.h"

// {6B1F3C52-9D0E-4E57-8A4B-2F7C1D5E9A30}
DEFINE_GUID(CLSID_MittigCam, 0x6b1f3c52, 0x9d0e, 0x4e57, 0x8a, 0x4b, 0x2f, 0x7c, 0x1d, 0x5e, 0x9a, 0x30);
DEFINE_GUID(MT_SUBTYPE_NV12, 0x3231564e, 0x0000, 0x0010, 0x80, 0x00, 0x00, 0xaa, 0x00, 0x38, 0x9b, 0x71);

static const wchar_t kClsid[] = L"{6B1F3C52-9D0E-4E57-8A4B-2F7C1D5E9A30}";
static const wchar_t kCategory[] = L"{860BB310-5D01-11D0-BD3B-00A0C911CE86}"; // VideoInputDevice
static const wchar_t kName[] = L"Mittig Camera";

static HMODULE g_module;
static volatile LONG g_objects;

struct Lock {
    CRITICAL_SECTION& cs;
    explicit Lock(CRITICAL_SECTION& c) : cs(c) { EnterCriticalSection(&cs); }
    ~Lock() { LeaveCriticalSection(&cs); }
};

static long atLeast(long value, long minimum) { return value < minimum ? minimum : value; }
static HRESULT dupString(const wchar_t* s, LPWSTR* out) {
    size_t bytes = (lstrlenW(s) + 1) * sizeof(wchar_t);
    *out = (LPWSTR)CoTaskMemAlloc(bytes);
    if (!*out) return E_OUTOFMEMORY;
    memcpy(*out, s, bytes);
    return S_OK;
}

// ---------------------------------------------------------------- Medientypen

struct Size { int w, h; };
static const Size kSizes[] = {{1280, 720}, {1920, 1080}, {960, 540}, {640, 360}, {640, 480}};
static const Pixel kPixels[] = {Pixel::NV12, Pixel::YUY2, Pixel::RGB24};
static const int kSizeCount = ARRAYSIZE(kSizes), kTypeCount = kSizeCount * ARRAYSIZE(kPixels);
static const REFERENCE_TIME kFrame = 333333, kMinFrame = 166666, kMaxFrame = 2000000; // 30, 60, 5 Bilder/s

static void freeType(AM_MEDIA_TYPE& t) {
    if (t.cbFormat) CoTaskMemFree(t.pbFormat);
    if (t.pUnk) t.pUnk->Release();
    memset(&t, 0, sizeof t);
}
static HRESULT copyType(AM_MEDIA_TYPE& d, const AM_MEDIA_TYPE& s) {
    AM_MEDIA_TYPE t = s;
    if (s.cbFormat) {
        t.pbFormat = (BYTE*)CoTaskMemAlloc(s.cbFormat);
        if (!t.pbFormat) return E_OUTOFMEMORY;
        memcpy(t.pbFormat, s.pbFormat, s.cbFormat);
    }
    if (t.pUnk) t.pUnk->AddRef();
    d = t;
    return S_OK;
}
static HRESULT cloneType(AM_MEDIA_TYPE** out, const AM_MEDIA_TYPE& s) {
    *out = (AM_MEDIA_TYPE*)CoTaskMemAlloc(sizeof(AM_MEDIA_TYPE));
    if (!*out) return E_OUTOFMEMORY;
    HRESULT hr = copyType(**out, s);
    if (FAILED(hr)) {
        CoTaskMemFree(*out);
        *out = nullptr;
    }
    return hr;
}
static const GUID& subtypeOf(Pixel p) {
    return p == Pixel::NV12 ? MT_SUBTYPE_NV12 : p == Pixel::YUY2 ? MEDIASUBTYPE_YUY2 : MEDIASUBTYPE_RGB24;
}
static DWORD imageBytes(Pixel p, int stride, int h) {
    return p == Pixel::NV12 ? stride * h * 3 / 2 : p == Pixel::YUY2 ? stride * h * 2 : ((stride * 3 + 3) & ~3) * h;
}
static HRESULT makeType(AM_MEDIA_TYPE& t, Pixel p, Size s) {
    memset(&t, 0, sizeof t);
    VIDEOINFOHEADER* v = (VIDEOINFOHEADER*)CoTaskMemAlloc(sizeof(VIDEOINFOHEADER));
    if (!v) return E_OUTOFMEMORY;
    memset(v, 0, sizeof *v);
    BITMAPINFOHEADER& b = v->bmiHeader;
    b.biSize = sizeof b;
    b.biWidth = s.w;
    b.biHeight = s.h;
    b.biPlanes = 1;
    b.biBitCount = p == Pixel::NV12 ? 12 : p == Pixel::YUY2 ? 16 : 24;
    b.biCompression = p == Pixel::RGB24 ? BI_RGB : subtypeOf(p).Data1;
    b.biSizeImage = imageBytes(p, s.w, s.h);
    v->AvgTimePerFrame = kFrame;
    v->dwBitRate = b.biSizeImage * 8 * 30;
    t.majortype = MEDIATYPE_Video;
    t.subtype = subtypeOf(p);
    t.bFixedSizeSamples = TRUE;
    t.lSampleSize = b.biSizeImage;
    t.formattype = FORMAT_VideoInfo;
    t.cbFormat = sizeof *v;
    t.pbFormat = (BYTE*)v;
    return S_OK;
}
// Reihenfolge: die Größe, in der die App sendet, zuerst
static HRESULT typeAt(int i, AM_MEDIA_TYPE& t, Size* size = nullptr) {
    int first = 0, w, h;
    if (FrameSource::activeSize(w, h))
        for (int k = 0; k < kSizeCount; k++)
            if (kSizes[k].w == w && kSizes[k].h == h) first = k;
    int s = i / (int)ARRAYSIZE(kPixels);
    int k = s == 0 ? first : s <= first ? s - 1 : s;
    if (size) *size = kSizes[k];
    return makeType(t, kPixels[i % ARRAYSIZE(kPixels)], kSizes[k]);
}

struct Format {
    Pixel pixel;
    int w, h, stride; // stride wie in pack()
    bool bottomUp;
    REFERENCE_TIME frame;
    DWORD bytes;
};
static bool parseType(const AM_MEDIA_TYPE& t, Format& f) {
    if (t.majortype != MEDIATYPE_Video || t.formattype != FORMAT_VideoInfo || !t.pbFormat || t.cbFormat < sizeof(VIDEOINFOHEADER)) return false;
    if (t.subtype == MT_SUBTYPE_NV12) f.pixel = Pixel::NV12;
    else if (t.subtype == MEDIASUBTYPE_YUY2) f.pixel = Pixel::YUY2;
    else if (t.subtype == MEDIASUBTYPE_RGB24) f.pixel = Pixel::RGB24;
    else return false;
    const VIDEOINFOHEADER* v = (const VIDEOINFOHEADER*)t.pbFormat;
    const LONG bw = v->bmiHeader.biWidth, bh = v->bmiHeader.biHeight;
    if (bw < 16 || bw > 8192 || bh == 0 || bh < -MT_MAX_HEIGHT || bh > MT_MAX_HEIGHT) return false;
    f.w = bw;
    f.h = bh < 0 ? -bh : bh;
    const RECT& r = v->rcTarget; // Renderer melden hier das Bild und in biWidth den Zeilenabstand
    if (r.right > r.left && r.bottom > r.top && r.left == 0 && r.top == 0 && r.right <= f.w && r.bottom == f.h) f.w = r.right;
    if (f.w < 16 || f.w > MT_MAX_WIDTH || f.h < 16 || (f.w & 1) || (f.h & 1) || (bw & 1)) return false;
    f.stride = f.pixel == Pixel::RGB24 ? (bw * 3 + 3) & ~3 : bw;
    f.bottomUp = bh > 0;
    f.frame = v->AvgTimePerFrame <= 0 ? kFrame : v->AvgTimePerFrame < kMinFrame ? kMinFrame : v->AvgTimePerFrame > kMaxFrame ? kMaxFrame : v->AvgTimePerFrame;
    f.bytes = imageBytes(f.pixel, bw, f.h);
    return true;
}

// ---------------------------------------------------------------- Aufzählungen

template <class I>
class ComObject : public I {
protected:
    volatile LONG refs_ = 1;
    ComObject() { InterlockedIncrement(&g_objects); }
    virtual ~ComObject() { InterlockedDecrement(&g_objects); }

public:
    STDMETHODIMP_(ULONG) AddRef() override { return InterlockedIncrement(&refs_); }
    STDMETHODIMP_(ULONG) Release() override {
        LONG n = InterlockedDecrement(&refs_);
        if (!n) delete this;
        return n;
    }
    STDMETHODIMP QueryInterface(REFIID id, void** out) override {
        if (!out) return E_POINTER;
        *out = nullptr;
        if (id != IID_IUnknown && id != __uuidof(I)) return E_NOINTERFACE;
        *out = static_cast<I*>(this);
        this->AddRef();
        return S_OK;
    }
};

class EnumPins : public ComObject<IEnumPins> {
    IPin* pin_;
    ULONG pos_;

public:
    EnumPins(IPin* pin, ULONG pos) : pin_(pin), pos_(pos) { pin_->AddRef(); }
    ~EnumPins() override { pin_->Release(); }
    STDMETHODIMP Next(ULONG n, IPin** out, ULONG* got) override {
        if (!out || (n != 1 && !got)) return E_POINTER;
        ULONG c = 0;
        if (n && pos_ == 0) {
            (out[0] = pin_)->AddRef();
            c = pos_ = 1;
        }
        if (got) *got = c;
        return c == n ? S_OK : S_FALSE;
    }
    STDMETHODIMP Skip(ULONG n) override {
        bool ok = pos_ + n <= 1;
        pos_ = 1;
        return ok ? S_OK : S_FALSE;
    }
    STDMETHODIMP Reset() override { pos_ = 0; return S_OK; }
    STDMETHODIMP Clone(IEnumPins** out) override {
        if (!out) return E_POINTER;
        *out = new (std::nothrow) EnumPins(pin_, pos_);
        return *out ? S_OK : E_OUTOFMEMORY;
    }
};

class EnumTypes : public ComObject<IEnumMediaTypes> {
    AM_MEDIA_TYPE preferred_ = {}; // von SetFormat gewählt, steht dann an erster Stelle
    bool has_ = false;
    int pos_ = 0;

    int count() const { return kTypeCount + (has_ ? 1 : 0); }

public:
    EnumTypes(const AM_MEDIA_TYPE* preferred, int pos) : pos_(pos) {
        if (preferred) has_ = SUCCEEDED(copyType(preferred_, *preferred));
    }
    ~EnumTypes() override { freeType(preferred_); }
    STDMETHODIMP Next(ULONG n, AM_MEDIA_TYPE** out, ULONG* got) override {
        if (!out || (n != 1 && !got)) return E_POINTER;
        ULONG c = 0;
        for (; c < n && pos_ < count(); c++, pos_++) {
            AM_MEDIA_TYPE t;
            HRESULT hr = has_ && pos_ == 0 ? copyType(t, preferred_) : typeAt(pos_ - (has_ ? 1 : 0), t);
            if (SUCCEEDED(hr)) {
                hr = cloneType(&out[c], t);
                freeType(t);
            }
            if (FAILED(hr)) break;
        }
        if (got) *got = c;
        return c == n ? S_OK : S_FALSE;
    }
    STDMETHODIMP Skip(ULONG n) override {
        pos_ = pos_ + n > (ULONG)count() ? count() + 1 : pos_ + (int)n;
        return pos_ <= count() ? S_OK : S_FALSE;
    }
    STDMETHODIMP Reset() override { pos_ = 0; return S_OK; }
    STDMETHODIMP Clone(IEnumMediaTypes** out) override {
        if (!out) return E_POINTER;
        *out = new (std::nothrow) EnumTypes(has_ ? &preferred_ : nullptr, pos_);
        return *out ? S_OK : E_OUTOFMEMORY;
    }
};

// ---------------------------------------------------------------- Filter mit einem Ausgang

class Filter;

class Pin : public IPin, public IAMStreamConfig, public IKsPropertySet, public IQualityControl {
    Filter& f_; // der Pin lebt im Filter, Referenzen zählt der Filter
    IPin* peer_ = nullptr;
    IMemInputPin* input_ = nullptr;
    IMemAllocator* alloc_ = nullptr;
    AM_MEDIA_TYPE type_ = {};      // ausgehandelt
    AM_MEDIA_TYPE preferred_ = {}; // über SetFormat gewählt
    HANDLE thread_ = nullptr, stop_, run_;

    HRESULT tryConnect(IPin* peer, const AM_MEDIA_TYPE& t);
    HRESULT agreeAllocator(DWORD bytes);
    void dropPeer();
    static unsigned __stdcall threadMain(void* self);
    void stream();

public:
    explicit Pin(Filter& f) : f_(f) {
        stop_ = CreateEventW(nullptr, TRUE, FALSE, nullptr);
        run_ = CreateEventW(nullptr, TRUE, FALSE, nullptr);
    }
    virtual ~Pin() {
        dropPeer();
        freeType(preferred_);
        CloseHandle(stop_);
        CloseHandle(run_);
    }
    HRESULT start();
    void setRunning(bool on) { on ? SetEvent(run_) : ResetEvent(run_); }
    void stop();

    STDMETHODIMP_(ULONG) AddRef() override;
    STDMETHODIMP_(ULONG) Release() override;
    STDMETHODIMP QueryInterface(REFIID id, void** out) override;

    // IPin
    STDMETHODIMP Connect(IPin* peer, const AM_MEDIA_TYPE* t) override;
    STDMETHODIMP ReceiveConnection(IPin*, const AM_MEDIA_TYPE*) override { return E_UNEXPECTED; }
    STDMETHODIMP Disconnect() override;
    STDMETHODIMP ConnectedTo(IPin** out) override;
    STDMETHODIMP ConnectionMediaType(AM_MEDIA_TYPE* t) override;
    STDMETHODIMP QueryPinInfo(PIN_INFO* info) override;
    STDMETHODIMP QueryDirection(PIN_DIRECTION* d) override {
        if (!d) return E_POINTER;
        *d = PINDIR_OUTPUT;
        return S_OK;
    }
    STDMETHODIMP QueryId(LPWSTR* id) override {
        if (!id) return E_POINTER;
        return dupString(L"Capture", id);
    }
    STDMETHODIMP QueryAccept(const AM_MEDIA_TYPE* t) override {
        if (!t) return E_POINTER;
        Format f;
        return parseType(*t, f) ? S_OK : S_FALSE;
    }
    STDMETHODIMP EnumMediaTypes(IEnumMediaTypes** out) override;
    STDMETHODIMP QueryInternalConnections(IPin**, ULONG*) override { return E_NOTIMPL; }
    STDMETHODIMP EndOfStream() override { return E_UNEXPECTED; }
    STDMETHODIMP BeginFlush() override { return E_UNEXPECTED; }
    STDMETHODIMP EndFlush() override { return E_UNEXPECTED; }
    STDMETHODIMP NewSegment(REFERENCE_TIME, REFERENCE_TIME, double) override { return S_OK; }

    // IAMStreamConfig
    STDMETHODIMP SetFormat(AM_MEDIA_TYPE* t) override;
    STDMETHODIMP GetFormat(AM_MEDIA_TYPE** out) override;
    STDMETHODIMP GetNumberOfCapabilities(int* count, int* size) override {
        if (!count || !size) return E_POINTER;
        *count = kTypeCount;
        *size = sizeof(VIDEO_STREAM_CONFIG_CAPS);
        return S_OK;
    }
    STDMETHODIMP GetStreamCaps(int i, AM_MEDIA_TYPE** out, BYTE* caps) override;

    // IKsPropertySet: weist den Pin als Kamerabild aus
    STDMETHODIMP Set(REFGUID, DWORD, void*, DWORD, void*, DWORD) override { return E_NOTIMPL; }
    STDMETHODIMP Get(REFGUID set, DWORD id, void*, DWORD, void* data, DWORD size, DWORD* used) override {
        if (set != AMPROPSETID_Pin) return E_PROP_SET_UNSUPPORTED;
        if (id != AMPROPERTY_PIN_CATEGORY) return E_PROP_ID_UNSUPPORTED;
        if (!data && !used) return E_POINTER;
        if (used) *used = sizeof(GUID);
        if (!data) return S_OK;
        if (size < sizeof(GUID)) return E_UNEXPECTED;
        *(GUID*)data = PIN_CATEGORY_CAPTURE;
        return S_OK;
    }
    STDMETHODIMP QuerySupported(REFGUID set, DWORD id, DWORD* support) override {
        if (set != AMPROPSETID_Pin) return E_PROP_SET_UNSUPPORTED;
        if (id != AMPROPERTY_PIN_CATEGORY) return E_PROP_ID_UNSUPPORTED;
        if (support) *support = KSPROPERTY_SUPPORT_GET;
        return S_OK;
    }

    // IQualityControl: eine Livequelle passt ihre Bildrate nicht an
    STDMETHODIMP Notify(IBaseFilter*, Quality) override { return S_OK; }
    STDMETHODIMP SetSink(IQualityControl*) override { return S_OK; }
};

class Filter : public ComObject<IBaseFilter> {
    friend class Pin;
    CRITICAL_SECTION cs_;
    Pin pin_;
    FILTER_STATE state_ = State_Stopped;
    IFilterGraph* graph_ = nullptr; // ohne AddRef, wie von DirectShow vorgeschrieben
    IReferenceClock* clock_ = nullptr;
    REFERENCE_TIME start_ = 0;
    wchar_t name_[128];

public:
    Filter() : pin_(*this) {
        InitializeCriticalSection(&cs_);
        lstrcpyW(name_, kName);
    }
    ~Filter() override {
        pin_.stop();
        if (clock_) clock_->Release();
        DeleteCriticalSection(&cs_);
    }

    STDMETHODIMP QueryInterface(REFIID id, void** out) override {
        if (!out) return E_POINTER;
        if (id == IID_IPersist || id == IID_IMediaFilter || id == IID_IBaseFilter || id == IID_IUnknown) {
            *out = static_cast<IBaseFilter*>(this);
            AddRef();
            return S_OK;
        }
        *out = nullptr;
        return E_NOINTERFACE;
    }
    STDMETHODIMP GetClassID(CLSID* id) override {
        if (!id) return E_POINTER;
        *id = CLSID_MittigCam;
        return S_OK;
    }

    // IMediaFilter
    STDMETHODIMP Stop() override {
        Lock l(cs_);
        pin_.stop();
        state_ = State_Stopped;
        return S_OK;
    }
    STDMETHODIMP Pause() override {
        Lock l(cs_);
        if (state_ == State_Stopped) {
            HRESULT hr = pin_.start();
            if (FAILED(hr)) return hr;
        }
        pin_.setRunning(false);
        state_ = State_Paused;
        return S_OK;
    }
    STDMETHODIMP Run(REFERENCE_TIME start) override {
        Lock l(cs_);
        if (state_ == State_Stopped) {
            HRESULT hr = pin_.start();
            if (FAILED(hr)) return hr;
        }
        start_ = start;
        state_ = State_Running;
        pin_.setRunning(true);
        return S_OK;
    }
    STDMETHODIMP GetState(DWORD, FILTER_STATE* s) override {
        if (!s) return E_POINTER;
        *s = state_;
        return state_ == State_Paused ? VFW_S_CANT_CUE : S_OK; // Livequelle: im Pausenzustand kein Bild
    }
    STDMETHODIMP SetSyncSource(IReferenceClock* c) override {
        Lock l(cs_);
        if (c) c->AddRef();
        if (clock_) clock_->Release();
        clock_ = c;
        return S_OK;
    }
    STDMETHODIMP GetSyncSource(IReferenceClock** c) override {
        if (!c) return E_POINTER;
        Lock l(cs_);
        if ((*c = clock_)) clock_->AddRef();
        return S_OK;
    }

    // IBaseFilter
    STDMETHODIMP EnumPins(IEnumPins** out) override {
        if (!out) return E_POINTER;
        *out = new (std::nothrow)::EnumPins(&pin_, 0);
        return *out ? S_OK : E_OUTOFMEMORY;
    }
    STDMETHODIMP FindPin(LPCWSTR id, IPin** out) override {
        if (!out) return E_POINTER;
        *out = nullptr;
        if (!id || lstrcmpW(id, L"Capture")) return VFW_E_NOT_FOUND;
        *out = &pin_;
        AddRef();
        return S_OK;
    }
    STDMETHODIMP QueryFilterInfo(FILTER_INFO* info) override {
        if (!info) return E_POINTER;
        Lock l(cs_);
        lstrcpynW(info->achName, name_, ARRAYSIZE(info->achName));
        if ((info->pGraph = graph_)) graph_->AddRef();
        return S_OK;
    }
    STDMETHODIMP JoinFilterGraph(IFilterGraph* g, LPCWSTR name) override {
        Lock l(cs_);
        graph_ = g;
        if (name) lstrcpynW(name_, name, ARRAYSIZE(name_));
        return S_OK;
    }
    STDMETHODIMP QueryVendorInfo(LPWSTR* s) override {
        if (!s) return E_POINTER;
        return dupString(L"Seven64", s);
    }
};

// ---------------------------------------------------------------- Pin

ULONG STDMETHODCALLTYPE Pin::AddRef() { return f_.AddRef(); }
ULONG STDMETHODCALLTYPE Pin::Release() { return f_.Release(); }

HRESULT STDMETHODCALLTYPE Pin::QueryInterface(REFIID id, void** out) {
    if (!out) return E_POINTER;
    if (id == IID_IUnknown || id == IID_IPin) *out = static_cast<IPin*>(this);
    else if (id == IID_IAMStreamConfig) *out = static_cast<IAMStreamConfig*>(this);
    else if (id == IID_IKsPropertySet) *out = static_cast<IKsPropertySet*>(this);
    else if (id == IID_IQualityControl) *out = static_cast<IQualityControl*>(this);
    else {
        *out = nullptr;
        return E_NOINTERFACE;
    }
    AddRef();
    return S_OK;
}

void Pin::dropPeer() {
    if (alloc_) alloc_->Decommit(), alloc_->Release();
    if (input_) input_->Release();
    if (peer_) peer_->Release();
    alloc_ = nullptr;
    input_ = nullptr;
    peer_ = nullptr;
    freeType(type_);
}

HRESULT Pin::agreeAllocator(DWORD bytes) {
    ALLOCATOR_PROPERTIES want = {}, got = {};
    input_->GetAllocatorRequirements(&want);
    want.cBuffers = atLeast(want.cBuffers, 2L);
    want.cbBuffer = atLeast(want.cbBuffer, (long)bytes);
    want.cbAlign = atLeast(want.cbAlign, 1L);
    for (int own = 0; own < 2; own++) {
        IMemAllocator* a = nullptr;
        HRESULT hr = own ? CoCreateInstance(CLSID_MemoryAllocator, nullptr, CLSCTX_INPROC_SERVER, IID_IMemAllocator, (void**)&a)
                         : input_->GetAllocator(&a);
        if (SUCCEEDED(hr)) hr = a->SetProperties(&want, &got);
        if (SUCCEEDED(hr) && got.cbBuffer < (long)bytes) hr = E_FAIL;
        if (SUCCEEDED(hr)) hr = input_->NotifyAllocator(a, FALSE);
        if (SUCCEEDED(hr)) {
            alloc_ = a;
            return S_OK;
        }
        if (a) a->Release();
        if (own) return hr;
    }
    return E_FAIL;
}

HRESULT Pin::tryConnect(IPin* peer, const AM_MEDIA_TYPE& t) {
    Format f;
    if (!parseType(t, f)) return VFW_E_TYPE_NOT_ACCEPTED;
    HRESULT hr = copyType(type_, t);
    if (FAILED(hr)) return hr;
    (peer_ = peer)->AddRef();
    hr = peer->ReceiveConnection(this, &type_);
    if (SUCCEEDED(hr)) {
        hr = peer->QueryInterface(IID_IMemInputPin, (void**)&input_);
        if (SUCCEEDED(hr)) hr = agreeAllocator(f.bytes);
        if (FAILED(hr)) peer->Disconnect();
    }
    if (FAILED(hr)) dropPeer();
    return hr;
}

HRESULT STDMETHODCALLTYPE Pin::Connect(IPin* peer, const AM_MEDIA_TYPE* t) {
    if (!peer) return E_POINTER;
    Lock l(f_.cs_);
    if (peer_) return VFW_E_ALREADY_CONNECTED;
    if (f_.state_ != State_Stopped) return VFW_E_NOT_STOPPED;
    PIN_DIRECTION d;
    if (FAILED(peer->QueryDirection(&d)) || d != PINDIR_INPUT) return VFW_E_INVALID_DIRECTION;
    if (t && t->majortype != GUID_NULL && t->subtype != GUID_NULL && t->formattype != GUID_NULL) return tryConnect(peer, *t);

    IEnumMediaTypes* e = nullptr;
    HRESULT hr = EnumMediaTypes(&e);
    if (FAILED(hr)) return hr;
    AM_MEDIA_TYPE* c = nullptr;
    HRESULT result = VFW_E_NO_ACCEPTABLE_TYPES;
    while (FAILED(result) && e->Next(1, &c, nullptr) == S_OK) {
        bool fits = !t || ((t->majortype == GUID_NULL || t->majortype == c->majortype) && (t->subtype == GUID_NULL || t->subtype == c->subtype) &&
                           (t->formattype == GUID_NULL || t->formattype == c->formattype));
        if (fits && SUCCEEDED(tryConnect(peer, *c))) result = S_OK;
        freeType(*c);
        CoTaskMemFree(c);
    }
    e->Release();
    return result;
}

HRESULT STDMETHODCALLTYPE Pin::Disconnect() {
    Lock l(f_.cs_);
    if (f_.state_ != State_Stopped) return VFW_E_NOT_STOPPED;
    if (!peer_) return S_FALSE;
    dropPeer();
    return S_OK;
}
HRESULT STDMETHODCALLTYPE Pin::ConnectedTo(IPin** out) {
    if (!out) return E_POINTER;
    Lock l(f_.cs_);
    if (!(*out = peer_)) return VFW_E_NOT_CONNECTED;
    peer_->AddRef();
    return S_OK;
}
HRESULT STDMETHODCALLTYPE Pin::ConnectionMediaType(AM_MEDIA_TYPE* t) {
    if (!t) return E_POINTER;
    Lock l(f_.cs_);
    if (peer_) return copyType(*t, type_);
    memset(t, 0, sizeof *t);
    return VFW_E_NOT_CONNECTED;
}
HRESULT STDMETHODCALLTYPE Pin::QueryPinInfo(PIN_INFO* info) {
    if (!info) return E_POINTER;
    (info->pFilter = &f_)->AddRef();
    info->dir = PINDIR_OUTPUT;
    lstrcpyW(info->achName, L"Capture");
    return S_OK;
}
HRESULT STDMETHODCALLTYPE Pin::EnumMediaTypes(IEnumMediaTypes** out) {
    if (!out) return E_POINTER;
    Lock l(f_.cs_);
    *out = new (std::nothrow) EnumTypes(preferred_.pbFormat ? &preferred_ : nullptr, 0);
    return *out ? S_OK : E_OUTOFMEMORY;
}
HRESULT STDMETHODCALLTYPE Pin::SetFormat(AM_MEDIA_TYPE* t) {
    Lock l(f_.cs_);
    if (f_.state_ != State_Stopped) return VFW_E_NOT_STOPPED;
    if (!t) { // zurück zur Vorgabe
        freeType(preferred_);
        return S_OK;
    }
    Format f;
    if (!parseType(*t, f)) return VFW_E_INVALIDMEDIATYPE;
    AM_MEDIA_TYPE copy;
    HRESULT hr = copyType(copy, *t);
    if (FAILED(hr)) return hr;
    freeType(preferred_);
    preferred_ = copy;
    if (peer_ && f_.graph_) return f_.graph_->Reconnect(this);
    return S_OK;
}
HRESULT STDMETHODCALLTYPE Pin::GetFormat(AM_MEDIA_TYPE** out) {
    if (!out) return E_POINTER;
    Lock l(f_.cs_);
    if (peer_) return cloneType(out, type_);
    if (preferred_.pbFormat) return cloneType(out, preferred_);
    AM_MEDIA_TYPE t;
    HRESULT hr = typeAt(0, t);
    if (SUCCEEDED(hr)) {
        hr = cloneType(out, t);
        freeType(t);
    }
    return hr;
}
HRESULT STDMETHODCALLTYPE Pin::GetStreamCaps(int i, AM_MEDIA_TYPE** out, BYTE* caps) {
    if (!out || !caps) return E_POINTER;
    if (i < 0) return E_INVALIDARG;
    if (i >= kTypeCount) return S_FALSE;
    AM_MEDIA_TYPE t;
    Size s;
    HRESULT hr = typeAt(i, t, &s);
    if (FAILED(hr)) return hr;
    hr = cloneType(out, t);
    VIDEO_STREAM_CONFIG_CAPS* c = (VIDEO_STREAM_CONFIG_CAPS*)caps;
    memset(c, 0, sizeof *c);
    c->guid = FORMAT_VideoInfo;
    c->InputSize = c->MinCroppingSize = c->MaxCroppingSize = c->MinOutputSize = c->MaxOutputSize = SIZE{s.w, s.h};
    c->CropGranularityX = c->CropGranularityY = 1;
    c->MinFrameInterval = kFrame;
    c->MaxFrameInterval = kMaxFrame;
    c->MinBitsPerSecond = t.lSampleSize * 8 * 5;
    c->MaxBitsPerSecond = t.lSampleSize * 8 * 30;
    freeType(t);
    return hr;
}

HRESULT Pin::start() {
    if (!peer_) return S_OK; // nicht verbundene Filter dürfen im Graphen mitlaufen
    HRESULT hr = alloc_->Commit();
    if (FAILED(hr)) return hr;
    ResetEvent(stop_);
    ResetEvent(run_);
    thread_ = (HANDLE)_beginthreadex(nullptr, 0, threadMain, this, 0, nullptr);
    return thread_ ? S_OK : E_OUTOFMEMORY;
}
void Pin::stop() {
    if (!thread_) return;
    SetEvent(stop_);
    alloc_->Decommit(); // löst ein wartendes GetBuffer
    WaitForSingleObject(thread_, INFINITE);
    CloseHandle(thread_);
    thread_ = nullptr;
}
unsigned __stdcall Pin::threadMain(void* self) {
    HRESULT com = CoInitializeEx(nullptr, COINIT_MULTITHREADED);
    ((Pin*)self)->stream();
    if (SUCCEEDED(com)) CoUninitialize();
    return 0;
}

void Pin::stream() {
    Format f;
    if (!parseType(type_, f)) return;
    FrameSource source;
    LARGE_INTEGER freq, now;
    QueryPerformanceFrequency(&freq);
    auto ticks = [&] { // Zeit in 100 ns
        QueryPerformanceCounter(&now);
        return (REFERENCE_TIME)((double)now.QuadPart * 1e7 / (double)freq.QuadPart);
    };
    REFERENCE_TIME next = ticks();
    LONGLONG index = 0;
    bool first = true;
    HANDLE both[2] = {stop_, run_};
    for (;;) {
        if (WaitForMultipleObjects(2, both, FALSE, INFINITE) == WAIT_OBJECT_0) return;
        REFERENCE_TIME t = ticks();
        if (next > t) {
            if (WaitForSingleObject(stop_, (DWORD)((next - t + 9999) / 10000)) == WAIT_OBJECT_0) return;
        } else if (t - next > 5 * f.frame) next = t; // nach einer Pause nicht nachholen
        next += f.frame;

        IMediaSample* sample = nullptr;
        if (FAILED(alloc_->GetBuffer(&sample, nullptr, nullptr, 0))) {
            if (WaitForSingleObject(stop_, 10) == WAIT_OBJECT_0) return;
            continue;
        }
        AM_MEDIA_TYPE* changed = nullptr; // manche Renderer ändern den Zeilenabstand im Betrieb
        if (sample->GetMediaType(&changed) == S_OK && changed) {
            Format n;
            if (parseType(*changed, n)) f = n;
            freeType(*changed);
            CoTaskMemFree(changed);
        }
        BYTE* data = nullptr;
        if (SUCCEEDED(sample->GetPointer(&data)) && sample->GetSize() >= (long)f.bytes) {
            source.fill(f.pixel, data, f.w, f.h, f.stride, f.bottomUp);
            sample->SetActualDataLength((long)f.bytes);
            sample->SetSyncPoint(TRUE);
            sample->SetPreroll(FALSE);
            sample->SetDiscontinuity(first);
            REFERENCE_TIME begin = 0;
            {
                // Kein Lock auf den Filter: Stop() hält ihn und wartet auf diesen Thread.
                IReferenceClock* c = f_.clock_;
                if (c && SUCCEEDED(c->GetTime(&begin))) begin -= f_.start_;
                else begin = index * f.frame;
            }
            if (begin < 0) begin = 0;
            REFERENCE_TIME end = begin + f.frame;
            sample->SetTime(&begin, &end);
            LONGLONG m = index, m1 = index + 1;
            sample->SetMediaTime(&m, &m1);
            HRESULT hr = input_->Receive(sample);
            first = false;
            index++;
            if (hr != S_OK) { // Empfänger will nichts mehr oder spült gerade
                sample->Release();
                if (WaitForSingleObject(stop_, 50) == WAIT_OBJECT_0) return;
                continue;
            }
        }
        sample->Release();
    }
}

// ---------------------------------------------------------------- COM und Registrierung

class Factory : public ComObject<IClassFactory> {
public:
    STDMETHODIMP CreateInstance(IUnknown* outer, REFIID id, void** out) override {
        if (!out) return E_POINTER;
        *out = nullptr;
        if (outer) return CLASS_E_NOAGGREGATION;
        Filter* f = new (std::nothrow) Filter();
        if (!f) return E_OUTOFMEMORY;
        HRESULT hr = f->QueryInterface(id, out);
        f->Release();
        return hr;
    }
    STDMETHODIMP LockServer(BOOL lock) override {
        lock ? InterlockedIncrement(&g_objects) : InterlockedDecrement(&g_objects);
        return S_OK;
    }
};

static LSTATUS writeKey(const wchar_t* path, const wchar_t* name, const wchar_t* value) {
    return RegSetKeyValueW(HKEY_CURRENT_USER, path, name, REG_SZ, value, (lstrlenW(value) + 1) * sizeof(wchar_t));
}
static void clsidPath(wchar_t* out, const wchar_t* suffix) {
    lstrcpyW(out, L"Software\\Classes\\CLSID\\");
    lstrcatW(out, suffix);
}
static void instancePath(wchar_t* out) {
    clsidPath(out, kCategory);
    lstrcatW(out, L"\\Instance\\");
    lstrcatW(out, kClsid);
}

extern "C" {

STDAPI DllRegisterServer() {
    wchar_t file[1024], key[256], sub[256];
    DWORD n = GetModuleFileNameW(g_module, file, ARRAYSIZE(file));
    if (!n || n == ARRAYSIZE(file)) return E_FAIL;
    clsidPath(key, kClsid);
    lstrcpyW(sub, key);
    lstrcatW(sub, L"\\InprocServer32");
    LSTATUS e = writeKey(key, nullptr, kName);
    if (!e) e = writeKey(sub, nullptr, file);
    if (!e) e = writeKey(sub, L"ThreadingModel", L"Both");
    instancePath(key);
    if (!e) e = writeKey(key, L"FriendlyName", kName);
    if (!e) e = writeKey(key, L"CLSID", kClsid);
    return HRESULT_FROM_WIN32(e);
}

STDAPI DllUnregisterServer() {
    wchar_t key[256];
    instancePath(key);
    LSTATUS a = RegDeleteTreeW(HKEY_CURRENT_USER, key);
    if (!a) RegDeleteKeyW(HKEY_CURRENT_USER, key);
    clsidPath(key, kClsid);
    LSTATUS b = RegDeleteTreeW(HKEY_CURRENT_USER, key);
    if (!b) RegDeleteKeyW(HKEY_CURRENT_USER, key);
    if (a && a != ERROR_FILE_NOT_FOUND) return HRESULT_FROM_WIN32(a);
    if (b && b != ERROR_FILE_NOT_FOUND) return HRESULT_FROM_WIN32(b);
    return S_OK;
}

STDAPI DllGetClassObject(REFCLSID cls, REFIID id, void** out) {
    if (!out) return E_POINTER;
    *out = nullptr;
    if (cls != CLSID_MittigCam) return CLASS_E_CLASSNOTAVAILABLE;
    Factory* f = new (std::nothrow) Factory();
    if (!f) return E_OUTOFMEMORY;
    HRESULT hr = f->QueryInterface(id, out);
    f->Release();
    return hr;
}

STDAPI DllCanUnloadNow() { return g_objects == 0 ? S_OK : S_FALSE; }

// Für die App: alle Kameras in der Reihenfolge, in der OpenCV sie nummeriert.
// Eine Zeile je Kamera, "Name\tGerätepfad\n". Rückgabe: Anzahl oder -1.
__declspec(dllexport) int WINAPI MtListCameras(wchar_t* out, int capacity) {
    if (!out || capacity < 1) return -1;
    out[0] = 0;
    HRESULT com = CoInitializeEx(nullptr, COINIT_MULTITHREADED);
    ICreateDevEnum* dev = nullptr;
    IEnumMoniker* e = nullptr;
    int count = -1, used = 0;
    if (SUCCEEDED(CoCreateInstance(CLSID_SystemDeviceEnum, nullptr, CLSCTX_INPROC_SERVER, IID_ICreateDevEnum, (void**)&dev))) {
        count = 0;
        if (dev->CreateClassEnumerator(CLSID_VideoInputDeviceCategory, &e, 0) == S_OK) {
            IMoniker* m = nullptr;
            while (e->Next(1, &m, nullptr) == S_OK) {
                IPropertyBag* bag = nullptr;
                if (SUCCEEDED(m->BindToStorage(nullptr, nullptr, IID_IPropertyBag, (void**)&bag))) {
                    const wchar_t* names[] = {L"FriendlyName", L"DevicePath"};
                    for (int i = 0; i < 2; i++) {
                        VARIANT v;
                        VariantInit(&v);
                        if (SUCCEEDED(bag->Read(names[i], &v, nullptr)) && v.vt == VT_BSTR)
                            for (const wchar_t* c = v.bstrVal; *c && used < capacity - 3; c++) out[used++] = *c < 32 ? L' ' : *c;
                        VariantClear(&v);
                        if (used < capacity - 1) out[used++] = i ? L'\n' : L'\t';
                    }
                    bag->Release();
                    count++;
                }
                m->Release();
            }
            e->Release();
        }
        dev->Release();
    }
    out[used] = 0;
    if (SUCCEEDED(com)) CoUninitialize();
    return count;
}

BOOL WINAPI DllMain(HINSTANCE module, DWORD reason, LPVOID) {
    if (reason == DLL_PROCESS_ATTACH) {
        g_module = module;
        DisableThreadLibraryCalls(module);
    }
    return TRUE;
}
}
