// Included inside App, after BrowserTools.inl. All operations are on the UI thread.
// A watch is passive, explicit and bounded. It never starts or repairs playback.
struct PlaybackWatchCapture {
    bool valid=false, finished=false;
    uint32_t polls=0;
    std::wstring text;
};
bool PlaybackWatchCurrent(BrowserToolPage const& page) noexcept {
    try{return BrowserToolCurrent(page);}catch(...){return false;}
}
IAsyncAction DisablePlaybackWatchMedia(CoreWebView2 core){
    auto lifetime=get_strong();
    auto operation=core.CallDevToolsProtocolMethodAsync(L"Media.disable",L"{}");
    auto deadline=GetTickCount64()+2000;
    while(operation.Status()==AsyncStatus::Started){
        co_await resume_after(50ms);co_await resume_foreground(dispatcher);
        if(GetTickCount64()>=deadline){try{operation.Cancel();}catch(hresult_error const&){}co_return;}
    }
    operation.GetResults();
}
IAsyncOperation<hstring> PlaybackWatchProtocol(BrowserToolPage page,hstring method){
    auto lifetime=get_strong();
    if(!BrowserToolCurrent(page))throw hresult_error(E_ABORT);
    auto operation=page.tab->web.CoreWebView2().CallDevToolsProtocolMethodAsync(method,L"{}");
    auto deadline=GetTickCount64()+2000;
    while(operation.Status()==AsyncStatus::Started){
        co_await resume_after(50ms);co_await resume_foreground(dispatcher);
        if(!BrowserToolCurrent(page)||GetTickCount64()>=deadline){
            try{operation.Cancel();}catch(hresult_error const&){}
            throw hresult_error(E_ABORT);
        }
    }
    if(!BrowserToolCurrent(page))throw hresult_error(E_ABORT);
    co_return operation.GetResults();
}
IAsyncAction CollectPlaybackWatch(BrowserToolPage page,uint32_t durationMs,std::shared_ptr<PlaybackWatchCapture> result){
    auto lifetime=get_strong();
    if(durationMs<1000||durationMs>120000)throw hresult_error(E_INVALIDARG);
    auto diagnostics=std::make_shared<ty::BrowserMediaDiagnostics>();
    std::vector<std::pair<CoreWebView2DevToolsProtocolEventReceiver,event_token>> subscriptions;
    std::wstring lastSnapshot,initialSnapshot,ending=L"not started";
    bool mediaAttempted=false,mediaEnabled=false,scriptInstalled=false;
    CoreWebView2 observedCore=page.tab->web.CoreWebView2();
    auto clockStart=GetTickCount64();
    std::wstring runtime=browserVersion; // Runtime belongs to this host; never from page JSON.
    try{
        auto file=co_await Package::Current().InstalledLocation().GetFileAsync(L"PlaybackWatch.js");
        auto script=co_await FileIO::ReadTextAsync(file);
        if(!BrowserToolCurrent(page))throw hresult_error(E_ABORT);
        WakeTab(page.tab);
        try{
            std::weak_ptr<Tab> weak=page.tab;
            for(auto method:{L"Media.playerErrorsRaised",L"Media.playerPropertiesChanged"}){
                auto receiver=page.tab->web.CoreWebView2().GetDevToolsProtocolEventReceiver(method);
                auto token=receiver.DevToolsProtocolEventReceived([diagnostics,weak,navigation=page.navigation,method](auto&&,CoreWebView2DevToolsProtocolEventReceivedEventArgs const& args){
                    if(auto tab=weak.lock();tab&&!tab->closed&&tab->navigationId==navigation)diagnostics->Observe(method,args.ParameterObjectAsJson());
                });subscriptions.emplace_back(receiver,token);
            }
            mediaAttempted=true;co_await PlaybackWatchProtocol(page,L"Media.enable");mediaEnabled=true;
        }catch(hresult_error const&){}
        co_await BrowserToolScript(page,script);scriptInstalled=true;
        auto startScript=L"window.__tyPlaybackWatch.start({durationMs:"+std::to_wstring(durationMs)+L",maxVideos:8,maxEvents:128})";
        auto first=ty::watch::Parse(co_await BrowserToolScript(page,hstring(startScript)));
        if(!first.valid||!first.ok||!first.running)throw hresult_error(E_FAIL);
        initialSnapshot=first.text;lastSnapshot=first.text;result->valid=true;
        clockStart=GetTickCount64();ending=L"time limit reached";
        while(GetTickCount64()-clockStart<durationMs){
            if(playbackWatchStop){ending=L"stopped by user";break;}
            if(!BrowserToolCurrent(page)){ending=L"page or selected tab changed; last valid sample retained";break;}
            co_await resume_after(1s);co_await resume_foreground(dispatcher);
            if(playbackWatchStop){ending=L"stopped by user";break;}
            if(!BrowserToolCurrent(page)){ending=L"page or selected tab changed; last valid sample retained";break;}
            auto parsed=ty::watch::Parse(co_await BrowserToolScript(page,L"window.__tyPlaybackWatch.sample()"));
            if(!parsed.valid||!parsed.ok){ending=L"invalid page response; last valid sample retained";break;}
            ++result->polls;lastSnapshot=parsed.text;
            if(!parsed.running){ending=L"page observer ended";result->finished=true;break;}
            if(!inSelfTest)SetStatus(L"Watching playback: "+std::to_wstring((GetTickCount64()-clockStart)/1000)+L" seconds. Use Stop watch after the error or transition; automatic stop after 120 seconds.");
        }
    }catch(hresult_error const&){ending=L"observer unavailable, page changed or response timed out; any last valid sample retained";}
    // Stop only the original document. Never inject cleanup into a new page.
    if(scriptInstalled&&PlaybackWatchCurrent(page))try{
        auto final=ty::watch::Parse(co_await BrowserToolScript(page,L"window.__tyPlaybackWatch.stop('host-stop')"));
        if(final.valid&&final.ok){lastSnapshot=final.text;result->finished=!final.running;result->valid=true;}
    }catch(hresult_error const&){ending+=L"; observer cleanup unconfirmed (page timer remains capped at 120 seconds)";}
    for(auto const& entry:subscriptions)try{entry.first.DevToolsProtocolEventReceived(entry.second);}catch(hresult_error const&){}
    // The original CoreWebView2 owns Media.enable. Disabling its diagnostics is
    // safe after navigation and does not evaluate code in the new document.
    if(mediaAttempted)try{co_await DisablePlaybackWatchMedia(observedCore);}catch(hresult_error const&){}
    std::wostringstream out;
    out<<L"TY UWP BROWSER "<<AppVersion()<<L" - PLAYBACK WATCH\nRuntime: "<<runtime<<L"\nHost stop: "<<ending
       <<L"\nHost samples after start: "<<result->polls<<L"\nHost elapsed milliseconds: "<<(GetTickCount64()-clockStart)<<L"\n";
    if(!initialSnapshot.empty())out<<L"\nINITIAL PAGE OBSERVATION\n"<<initialSnapshot;
    out<<L"\nLAST PAGE OBSERVATION\n"<<(lastSnapshot.empty()?L"No valid observation received.\n":lastSnapshot);
    out<<L"\n"<<(mediaEnabled?diagnostics->Report():L"Optional runtime media details unavailable.\n");
    out<<L"\nSCOPE\nStart before the ad-to-movie transition, then stop after the error or stable playback. Events can help locate a wait for a key, a numeric media error, or a player replacement; they do not identify the root cause alone. Page observations can be incomplete or spoofed by a page. No private URLs, titles, page text, cookies, DRM messages or content keys are saved. No video frames are copied. Cross-origin frames and closed shadow roots may be inaccessible.\n"
       <<L"Capability, an attached CDM and an HDR desktop are not proof of a service license, intended-title playback or HDR at the display. Use Playback check for the short frame/time and display observation; compare the same included title in Edge if Ty fails. Record visible service errors separately without publishing unique support IDs.\n";
    result->text=out.str();
}
fire_and_forget PlaybackWatch(){
    auto lifetime=get_strong();
    if(playbackWatchOpen){playbackWatchStop=true;SetStatus(L"Stopping the playback watch; retaining the collected observations.");co_return;}
    if(!BrowserToolAvailable()){SetStatus(L"Finish the other browser diagnostic before starting a playback watch.");co_return;}
    playbackWatchOpen=true;playbackWatchStop=false;
    try{
        auto page=BrowserToolCapture(Active());auto result=std::make_shared<PlaybackWatchCapture>();
        SetStatus(L"Watching this page for up to 120 seconds. Start before the ad ends; Stop watch keeps the evidence.");
        co_await CollectPlaybackWatch(page,120000,result);
        auto name=L"playback-watch-"+std::to_wstring(winrt::clock::now().time_since_epoch().count())+L".txt";
        auto saved=co_await ApplicationData::Current().LocalFolder().CreateFileAsync(name,CreationCollisionOption::GenerateUniqueName);
        co_await FileIO::WriteTextAsync(saved,result->text);co_await resume_foreground(dispatcher);
        ContentDialog dialog;Themed(dialog);dialog.Title(box_value(L"Playback watch report"));
        TextBox details;details.IsReadOnly(true);details.AcceptsReturn(true);details.TextWrapping(TextWrapping::Wrap);details.Text(result->text);
        ScrollViewer scroll;scroll.Content(details);scroll.MaxHeight(460);dialog.Content(scroll);dialog.PrimaryButtonText(L"Save a copy");dialog.CloseButtonText(L"Close");
        SetStatus(result->valid?L"Playback watch saved. Its observations do not prove the movie or HDR works.":L"Playback watch saved with no valid page sample; see the report.");
        if(co_await dialog.ShowAsync()==ContentDialogResult::Primary){FileSavePicker picker;picker.SuggestedFileName(L"Ty-playback-watch");picker.FileTypeChoices().Insert(L"Text report",single_threaded_vector<hstring>({L".txt"}));auto output=co_await picker.PickSaveFileAsync();if(output)co_await FileIO::WriteTextAsync(output,result->text);}
    }catch(hresult_error const&){SetStatus(L"Playback watch could not finish. Wait for a loaded browser page and try again.");}
    playbackWatchOpen=false;playbackWatchStop=false;
}

fire_and_forget PlaybackWatchCheck(){
    auto lifetime=get_strong();if(!BrowserToolAvailable())co_return;
    auto original=Active();auto originalMovie=movie;auto history=closedTabs;
    inSelfTest=true;playbackWatchOpen=true;playbackWatchStop=false;
    using namespace Windows::Data::Json;JsonArray checks;bool passed=true;std::wstring failure;
    std::shared_ptr<Tab> fixture;std::shared_ptr<PlaybackWatchCapture> capture;
    auto require=[&](wchar_t const* name,bool ok){JsonObject item;item.Insert(L"name",JsonValue::CreateStringValue(name));item.Insert(L"passed",JsonValue::CreateBooleanValue(ok));checks.Append(item);if(!ok)throw hresult_error(E_FAIL);};
    try{
        ShowMovie(false);fixture=NewTab(L"https://ty-browser.test/PlaybackWatchFixture.html");require(L"Owned fixture created",fixture!=nullptr);
        co_await BrowserToolWaitPage(fixture,L"https://ty-browser.test/PlaybackWatchFixture.html");auto page=BrowserToolCapture(fixture);
        require(L"Owned fixture loaded",BrowserToolCurrent(page));
        // The fixture alone schedules synthetic events; the observer never does this on a website.
        co_await BrowserToolScript(page,L"window.tyScheduleWatchFixture() ");
        capture=std::make_shared<PlaybackWatchCapture>();co_await CollectPlaybackWatch(page,4000,capture);
        require(L"Native collector accepted bounded report",capture->valid&&capture->polls>=2);
        require(L"Observer stopped at end of bounded capture",capture->finished);
        require(L"Synthetic encrypted and waitingforkey events recorded",capture->text.find(L" s: encrypted; ")!=std::wstring::npos&&capture->text.find(L" s: waitingforkey; ")!=std::wstring::npos);
        require(L"Fixture private marker absent from saved report",capture->text.find(L"TY_PRIVATE_WATCH_SENTINEL")==std::wstring::npos);
        auto before=fixture->navigationId;fixture->web.CoreWebView2().Navigate(L"https://ty-browser.test/Start.html");
        co_await BrowserToolWaitPage(fixture,L"https://ty-browser.test/Start.html");require(L"Old page binding invalid after navigation",before!=fixture->navigationId&&!BrowserToolCurrent(page));
        bool rejected=false;try{co_await BrowserToolScript(page,L"window.__tyPlaybackWatch.sample()");}catch(hresult_error const&){rejected=true;}
        require(L"Stale page sample refused",rejected);
    }catch(hresult_error const&){passed=false;failure=L"Owned fixture check failed; see individual checks.";}
    if(fixture&&!fixture->closed)try{CloseSpecificTab(fixture);}catch(hresult_error const&){passed=false;}
    if(original&&!original->closed){auto found=std::find(tabList.begin(),tabList.end(),original);if(found!=tabList.end()){tabs.SelectedIndex(static_cast<int>(found-tabList.begin()));ShowTab();}}
    ShowMovie(originalMovie);closedTabs=std::move(history);inSelfTest=false;playbackWatchOpen=false;playbackWatchStop=false;
    JsonObject report;report.Insert(L"passed",JsonValue::CreateBooleanValue(passed));report.Insert(L"checks",checks);report.Insert(L"error",JsonValue::CreateStringValue(failure));
    report.Insert(L"scope",JsonValue::CreateStringValue(L"Installed native collector and owned packaged page with synthetic encrypted/waiting events. No service license, commercial movie or physical HDR proof."));
    try{auto file=co_await ApplicationData::Current().LocalFolder().CreateFileAsync(L"playback-watch-check.json",CreationCollisionOption::ReplaceExisting);co_await FileIO::WriteTextAsync(file,report.Stringify());
        if(capture){auto textFile=co_await ApplicationData::Current().LocalFolder().CreateFileAsync(L"playback-watch-fixture.txt",CreationCollisionOption::ReplaceExisting);co_await FileIO::WriteTextAsync(textFile,capture->text);}
    }catch(hresult_error const&){}
    SetStatus(passed?L"Playback watch fixture passed. See playback-watch-check.json.":L"Playback watch fixture failed. See playback-watch-check.json.");
}
