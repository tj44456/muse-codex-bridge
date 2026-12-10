#include <windows.h>
#include <winrt/base.h>
#include "../src/PlaybackWatchReport.h"
#include <cassert>
#include <iostream>

using namespace winrt::Windows::Data::Json;
JsonObject Video(int slot = 1) {
    JsonObject v;
    v.Insert(L"slot",JsonValue::CreateNumberValue(slot));
    v.Insert(L"present",JsonValue::CreateBooleanValue(true));
    for (auto name : {L"time",L"rate",L"width",L"height",L"readyState",L"networkState",L"frames",L"dropped",L"errorCode"})
        v.Insert(name,JsonValue::CreateNullValue());
    for (auto name : {L"paused",L"seeking",L"ended",L"mediaKeysAttached"}) v.Insert(name,JsonValue::CreateNullValue());
    v.SetNamedValue(L"time",JsonValue::CreateNumberValue(42.5));
    v.SetNamedValue(L"width",JsonValue::CreateNumberValue(1920));
    v.SetNamedValue(L"height",JsonValue::CreateNumberValue(1080));
    v.SetNamedValue(L"mediaKeysAttached",JsonValue::CreateBooleanValue(true));
    return v;
}
JsonObject Report() {
    JsonObject r;
    for (auto [name,value] : {std::pair{L"schema",1.0},{L"elapsedMs",2000.0},{L"durationMs",120000.0},
            {L"maxVideos",8.0},{L"maxEvents",128.0},{L"inspectedDocuments",1.0},{L"blockedFrames",0.0},{L"droppedEvents",0.0}})
        r.Insert(name,JsonValue::CreateNumberValue(value));
    r.Insert(L"ok",JsonValue::CreateBooleanValue(true)); r.Insert(L"running",JsonValue::CreateBooleanValue(false));
    r.Insert(L"reason",JsonValue::CreateStringValue(L"manual")); r.Insert(L"truncated",JsonValue::CreateBooleanValue(false));
    JsonArray videos; videos.Append(Video()); r.Insert(L"videos",videos);
    JsonObject event; event.Insert(L"type",JsonValue::CreateStringValue(L"waitingforkey"));
    event.Insert(L"elapsedMs",JsonValue::CreateNumberValue(1000)); event.Insert(L"video",Video());
    JsonArray events; events.Append(event); r.Insert(L"events",events);
    return r;
}
int main() {
    winrt::init_apartment();
    auto r = Report(); auto parsed = ty::watch::Parse(r.Stringify());
    assert(parsed.valid && parsed.ok && !parsed.running && parsed.reason == L"manual");
    assert(parsed.elapsedMs == 2000 && parsed.eventCount == 1 && parsed.videoCount == 1);
    for (auto text : {L"waitingforkey",L"1920 x 1080",L"Capability does not prove a successful license",L"not titles or ad/movie phases"})
        assert(parsed.text.find(text) != std::wstring::npos);
    // Unknown fields are ignored everywhere, never rendered.
    r.Insert(L"url",JsonValue::CreateStringValue(L"https://SECRET-TOP/?cookie=SECRET"));
    r.GetNamedArray(L"videos").GetObjectAt(0).Insert(L"title",JsonValue::CreateStringValue(L"SECRET-TITLE"));
    auto e = r.GetNamedArray(L"events").GetObjectAt(0);
    e.Insert(L"message",JsonValue::CreateStringValue(L"SECRET-ERROR"));
    e.GetNamedObject(L"video").Insert(L"key",JsonValue::CreateStringValue(L"SECRET-KEY"));
    parsed = ty::watch::Parse(r.Stringify()); assert(parsed.valid && parsed.text.find(L"SECRET") == std::wstring::npos);
    // Rejected operation remains a valid report, and preserves running state.
    r = Report(); r.SetNamedValue(L"ok",JsonValue::CreateBooleanValue(false));
    r.SetNamedValue(L"running",JsonValue::CreateBooleanValue(true)); r.SetNamedValue(L"reason",JsonValue::CreateStringValue(L"already-running"));
    parsed = ty::watch::Parse(r.Stringify()); assert(parsed.valid && !parsed.ok && parsed.running);
    for (auto field : {L"reason",L"schema",L"elapsedMs",L"ok",L"videos",L"events"}) {
        r = Report(); r.Remove(field); assert(!ty::watch::Parse(r.Stringify()).valid);
    }
    for (auto raw : {L"null",L"[]",L"not-json",L"{",L"{\"schema\":NaN}",L"\"{}\""})
        assert(!ty::watch::Parse(raw).valid);
    for (auto field : {L"schema",L"elapsedMs",L"maxVideos",L"maxEvents",L"durationMs",L"inspectedDocuments",L"blockedFrames",L"droppedEvents"}) {
        r = Report(); r.SetNamedValue(field,JsonValue::CreateBooleanValue(true)); assert(!ty::watch::Parse(r.Stringify()).valid);
        r = Report(); r.SetNamedValue(field,JsonValue::CreateNumberValue(-1)); assert(!ty::watch::Parse(r.Stringify()).valid);
    }
    for (auto [field,value] : {std::pair{L"schema",2.0},{L"durationMs",120001.0},{L"maxVideos",9.0},{L"maxEvents",129.0},
            {L"inspectedDocuments",17.0},{L"blockedFrames",33.0},{L"droppedEvents",1000001.0},{L"elapsedMs",120001.0}}) {
        r = Report(); r.SetNamedValue(field,JsonValue::CreateNumberValue(value)); assert(!ty::watch::Parse(r.Stringify()).valid);
    }
    r = Report(); r.SetNamedValue(L"reason",JsonValue::CreateStringValue(L"SECRET-REASON"));
    parsed = ty::watch::Parse(r.Stringify()); assert(!parsed.valid && parsed.reason == L"invalid_report" && parsed.text.find(L"SECRET") == std::wstring::npos);
    r = Report(); r.GetNamedArray(L"events").GetObjectAt(0).SetNamedValue(L"type",JsonValue::CreateStringValue(L"SECRET-EVENT"));
    assert(!ty::watch::Parse(r.Stringify()).valid);
    for (auto field : {L"slot",L"time",L"width",L"height",L"readyState",L"networkState",L"frames",L"dropped",L"errorCode"}) {
        r = Report(); r.GetNamedArray(L"videos").GetObjectAt(0).SetNamedValue(field,JsonValue::CreateStringValue(L"SECRET-NUMBER"));
        parsed = ty::watch::Parse(r.Stringify()); assert(!parsed.valid && parsed.text.find(L"SECRET") == std::wstring::npos);
    }
    r = Report(); r.GetNamedArray(L"videos").GetObjectAt(0).SetNamedValue(L"paused",JsonValue::CreateStringValue(L"true")); assert(!ty::watch::Parse(r.Stringify()).valid);
    r = Report(); r.GetNamedArray(L"videos").GetObjectAt(0).SetNamedValue(L"frames",JsonValue::CreateNumberValue(0.5)); assert(!ty::watch::Parse(r.Stringify()).valid);
    r = Report(); r.GetNamedArray(L"videos").GetObjectAt(0).SetNamedValue(L"width",JsonValue::CreateNumberValue(131073)); assert(!ty::watch::Parse(r.Stringify()).valid);
    r = Report(); r.GetNamedArray(L"videos").GetObjectAt(0).SetNamedValue(L"errorCode",JsonValue::CreateNumberValue(0)); assert(!ty::watch::Parse(r.Stringify()).valid);
    r = Report(); r.GetNamedArray(L"videos").Append(Video()); assert(!ty::watch::Parse(r.Stringify()).valid);
    r = Report(); for (int i=2;i<=9;++i) r.GetNamedArray(L"videos").Append(Video(i)); assert(!ty::watch::Parse(r.Stringify()).valid);
    r = Report(); e = r.GetNamedArray(L"events").GetObjectAt(0);
    for (int i=1;i<129;++i) r.GetNamedArray(L"events").Append(e); assert(!ty::watch::Parse(r.Stringify()).valid);
    r = Report(); r.GetNamedArray(L"events").GetObjectAt(0).SetNamedValue(L"elapsedMs",JsonValue::CreateNumberValue(2001)); assert(!ty::watch::Parse(r.Stringify()).valid);
    r = Report(); e = JsonObject::Parse(r.GetNamedArray(L"events").GetObjectAt(0).Stringify());
    e.SetNamedValue(L"elapsedMs",JsonValue::CreateNumberValue(999)); r.GetNamedArray(L"events").Append(e); assert(!ty::watch::Parse(r.Stringify()).valid);
    r = Report(); r.SetNamedValue(L"events",JsonArray{}); r.SetNamedValue(L"videos",JsonArray{});
    r.SetNamedValue(L"reason",JsonValue::CreateStringValue(L"idle")); parsed=ty::watch::Parse(r.Stringify()); assert(parsed.valid && parsed.videoCount==0 && parsed.eventCount==0);
    assert(!ty::watch::Parse(winrt::hstring(std::wstring(65537,L' '))).valid);
    std::wstring nested=L"{\"unknown\":"; for(int i=0;i<13;++i)nested+=L"[";nested+=L"0";for(int i=0;i<13;++i)nested+=L"]";nested+=L"}";
    assert(!ty::watch::Parse(winrt::hstring(nested)).valid);
    std::cout << "Playback watch report parser: bounded schema, rejected cases and privacy assertions passed.\n";
}
