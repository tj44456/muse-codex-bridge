#pragma once
#include <winrt/Windows.Data.Json.h>
#include <winrt/Windows.Foundation.Collections.h>
#include <cmath>
#include <iomanip>
#include <initializer_list>
#include <locale>
#include <optional>
#include <set>
#include <sstream>
#include <string>
#include <string_view>
#include <vector>

// Page observations are untrusted diagnostics. Never copy arbitrary strings,
// URLs, titles, messages, DRM data or keys into the native report.
namespace ty::watch {
struct Parsed {
    bool valid = false, running = false, ok = false;
    std::wstring reason = L"invalid_report", text;
    double elapsedMs = 0;
    size_t eventCount = 0, videoCount = 0;
};

namespace detail {
using namespace winrt::Windows::Data::Json;
struct Invalid {};
inline void Require(bool condition) { if (!condition) throw Invalid{}; }

// At most 128 KiB of UTF-16 input, with shallow structure even for ignored
// properties. This preflight does not interpret strings or replace JSON parsing.
inline bool Bounded(std::wstring_view raw) {
    if (raw.empty() || raw.size() > 65536) return false;
    size_t depth = 0; bool quoted = false, escaped = false;
    for (wchar_t ch : raw) {
        if (quoted) {
            if (escaped) escaped = false;
            else if (ch == L'\\') escaped = true;
            else if (ch == L'"') quoted = false;
        } else if (ch == L'"') quoted = true;
        else if (ch == L'{' || ch == L'[') { if (++depth > 12) return false; }
        else if (ch == L'}' || ch == L']') { if (depth == 0) return false; --depth; }
    }
    return !quoted && depth == 0;
}

inline IJsonValue Field(JsonObject const& object, wchar_t const* name) {
    Require(object.HasKey(name)); return object.GetNamedValue(name);
}
inline bool Boolean(JsonObject const& object, wchar_t const* name) {
    auto value = Field(object,name); Require(value.ValueType() == JsonValueType::Boolean);
    return value.GetBoolean();
}
inline std::optional<bool> NullableBoolean(JsonObject const& object, wchar_t const* name) {
    auto value = Field(object,name);
    if (value.ValueType() == JsonValueType::Null) return {};
    Require(value.ValueType() == JsonValueType::Boolean); return value.GetBoolean();
}
inline std::optional<double> Number(JsonObject const& object, wchar_t const* name,
        double low, double high, bool integer = false, bool nullable = false) {
    auto value = Field(object,name);
    if (nullable && value.ValueType() == JsonValueType::Null) return {};
    Require(value.ValueType() == JsonValueType::Number);
    auto number = value.GetNumber();
    Require(std::isfinite(number) && number >= low && number <= high && (!integer || std::trunc(number) == number));
    return number;
}
inline double RequiredNumber(JsonObject const& object, wchar_t const* name,
        double low, double high, bool integer = false) {
    return *Number(object,name,low,high,integer);
}
inline wchar_t const* Choice(JsonObject const& object, wchar_t const* field,
        std::initializer_list<wchar_t const*> allowed) {
    auto value = Field(object,field); Require(value.ValueType() == JsonValueType::String);
    auto text = value.GetString(); Require(text.size() <= 32);
    for (auto literal : allowed) if (text == literal) return literal;
    throw Invalid{};
}
inline JsonArray Array(JsonObject const& object, wchar_t const* name, size_t maximum) {
    auto value = Field(object,name); Require(value.ValueType() == JsonValueType::Array);
    auto array = value.GetArray(); Require(array.Size() <= maximum); return array;
}
inline JsonObject Object(IJsonValue const& value) {
    Require(value.ValueType() == JsonValueType::Object); return value.GetObject();
}

struct Video {
    unsigned slot = 0; bool present = false;
    std::optional<double> time, rate, width, height, ready, network, frames, dropped, error;
    std::optional<bool> paused, seeking, ended, keys;
};
inline Video ReadVideo(JsonObject const& object, size_t maxVideos) {
    Video video;
    video.slot = static_cast<unsigned>(RequiredNumber(object,L"slot",1,static_cast<double>(maxVideos),true));
    video.present = Boolean(object,L"present");
    video.time = Number(object,L"time",0,1e12,false,true);
    video.rate = Number(object,L"rate",-16,16,false,true);
    video.width = Number(object,L"width",0,131072,true,true);
    video.height = Number(object,L"height",0,131072,true,true);
    video.ready = Number(object,L"readyState",0,4,true,true);
    video.network = Number(object,L"networkState",0,3,true,true);
    video.frames = Number(object,L"frames",0,9007199254740991.0,true,true);
    video.dropped = Number(object,L"dropped",0,9007199254740991.0,true,true);
    video.error = Number(object,L"errorCode",1,4,true,true);
    video.paused = NullableBoolean(object,L"paused");
    video.seeking = NullableBoolean(object,L"seeking");
    video.ended = NullableBoolean(object,L"ended");
    video.keys = NullableBoolean(object,L"mediaKeysAttached");
    return video;
}
inline wchar_t const* Flag(std::optional<bool> value) {
    return !value ? L"unknown" : *value ? L"yes" : L"no";
}
inline void Metric(std::wostringstream& out, std::optional<double> value, bool integer = false) {
    if (!value) out << L"unknown";
    else if (integer) out << std::fixed << std::setprecision(0) << *value << std::setprecision(2);
    else out << std::fixed << std::setprecision(2) << *value;
}
inline void Brief(std::wostringstream& out, Video const& video) {
    out << L"video " << video.slot << L"; present " << (video.present ? L"yes" : L"no") << L"; time ";
    Metric(out,video.time); out << L" s; size "; Metric(out,video.width,true); out << L" x "; Metric(out,video.height,true);
    out << L"; ready "; Metric(out,video.ready,true); out << L"; media error "; Metric(out,video.error,true);
}
} // namespace detail

inline Parsed Parse(winrt::hstring const& json) noexcept {
    Parsed result;
    try {
        using namespace detail;
        Require(Bounded({json.c_str(),json.size()}));
        auto object = JsonObject::Parse(json);
        Require(RequiredNumber(object,L"schema",1,1,true) == 1);
        auto ok = Boolean(object,L"ok"), running = Boolean(object,L"running");
        auto reason = Choice(object,L"reason", {L"idle",L"started",L"sample",L"manual",L"navigation",L"pagehide",L"timeout",L"host-stop",L"invalid-options",L"already-running",L"unavailable"});
        auto duration = RequiredNumber(object,L"durationMs",1000,120000,true);
        auto elapsed = RequiredNumber(object,L"elapsedMs",0,duration);
        auto maxVideos = static_cast<size_t>(RequiredNumber(object,L"maxVideos",1,8,true));
        auto maxEvents = static_cast<size_t>(RequiredNumber(object,L"maxEvents",1,128,true));
        auto documents = RequiredNumber(object,L"inspectedDocuments",0,16,true);
        auto blocked = RequiredNumber(object,L"blockedFrames",0,32,true);
        auto droppedEvents = RequiredNumber(object,L"droppedEvents",0,1000000,true);
        auto truncated = Boolean(object,L"truncated");
        auto videos = Array(object,L"videos",maxVideos), events = Array(object,L"events",maxEvents);
        std::vector<Video> snapshots; std::set<unsigned> slots;
        for (auto const& value : videos) {
            auto video = ReadVideo(Object(value),maxVideos);
            Require(slots.insert(video.slot).second); snapshots.push_back(video);
        }
        std::wostringstream out; out.imbue(std::locale::classic()); out << std::fixed << std::setprecision(2);
        out << L"PASSIVE PLAYBACK WATCH\nState: " << reason << L"; running: " << (running ? L"yes" : L"no")
            << L"; request accepted: " << (ok ? L"yes" : L"no") << L"\nObserved " << elapsed / 1000.0
            << L" seconds of a maximum " << duration / 1000.0 << L" seconds.\n";
        out << L"Video slots: " << snapshots.size() << L"; events: " << events.Size() << L"; dropped events: " << std::setprecision(0) << droppedEvents
            << L"; documents: " << documents << L"; inaccessible frames: " << blocked << std::setprecision(2)
            << L"; limit reached: " << (truncated ? L"yes" : L"no") << L"\n\nEVENT TIMELINE\n";
        if (events.Size() == 0) out << L"No allowed events were observed. This does not prove that playback or licensing succeeded.\n";
        double previous = -1;
        for (auto const& value : events) {
            auto event = Object(value);
            auto name = Choice(event,L"type", {L"encrypted",L"waitingforkey",L"error",L"loadedmetadata",L"playing",L"waiting",L"stalled",L"emptied",L"loadstart",L"ended",L"pause",L"abort"});
            auto at = RequiredNumber(event,L"elapsedMs",0,elapsed); Require(at >= previous); previous = at;
            auto video = ReadVideo(Object(Field(event,L"video")),maxVideos);
            out << at / 1000.0 << L" s: " << name << L"; "; Brief(out,video); out << L"\n";
        }
        out << L"\nLAST OBSERVED VIDEO SNAPSHOTS\nPresence and media values are retained from the last observation; Stop does not resample the page.\n";
        if (snapshots.empty()) out << L"No accessible video element was observed; inaccessible frames or a different player can hide it.\n";
        for (auto const& video : snapshots) {
            Brief(out,video); out << L"\n  rate "; Metric(out,video.rate);
            out << L"; paused " << Flag(video.paused) << L"; seeking " << Flag(video.seeking) << L"; ended " << Flag(video.ended)
                << L"; network "; Metric(out,video.network,true);
            out << L"; frames "; Metric(out,video.frames,true); out << L"; dropped "; Metric(out,video.dropped,true);
            out << L"; MediaKeys attached " << Flag(video.keys) << L"\n";
        }
        out << L"\nSCOPE\nAn encrypted event or attached MediaKeys indicates a protected-media path, not an accepted service license. A waitingforkey event indicates waiting, not its cause. Capability does not prove a successful license.\n"
            << L"Slots identify observed elements, not titles or ad/movie phases. Page-provided dimensions and events do not establish sustained intended-movie playback, HDCP or physical HDR output. Cross-origin frames and closed shadow roots may be unavailable.\n"
            << L"This watch does not issue playback commands, request licenses, collect media URLs, read page text or copy keys/cookies. A missing event is not evidence that the event did not happen outside this observation.\n";
        auto text = out.str(); Require(text.size() <= 65536);
        result.valid = true; result.ok = ok; result.running = running;
        result.reason = reason; result.elapsedMs = elapsed; result.eventCount = events.Size(); result.videoCount = snapshots.size();
        result.text = std::move(text);
    } catch (...) {
        result = Parsed{};
        result.text = L"Playback watch report was unavailable or invalid. No untrusted report strings were retained.\n";
    }
    return result;
}
} // namespace ty::watch
