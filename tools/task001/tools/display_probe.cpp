// Read-only DXGI and Windows display state. Does not create a renderer or change modes.
#include <windows.h>
#include <dxgi1_6.h>
#include <wrl/client.h>
#include <iostream>
#include <iomanip>
#include <vector>
using Microsoft::WRL::ComPtr;
int wmain() {
  SetProcessDPIAware();
  ComPtr<IDXGIFactory1> factory;
  if(FAILED(CreateDXGIFactory1(IID_PPV_ARGS(&factory)))) return 1;
  std::wcout << L"Read-only display probe; no HDCP/session or delivered-video claim\n";
  for(UINT ai=0;;++ai) {
    ComPtr<IDXGIAdapter1> adapter;
    if(factory->EnumAdapters1(ai,&adapter)==DXGI_ERROR_NOT_FOUND)break;
    DXGI_ADAPTER_DESC1 ad{};adapter->GetDesc1(&ad);
    std::wcout << L"Adapter: " << ad.Description << L"\n";
    for(UINT oi=0;;++oi) {
      ComPtr<IDXGIOutput> output;
      if(adapter->EnumOutputs(oi,&output)==DXGI_ERROR_NOT_FOUND)break;
      ComPtr<IDXGIOutput6> output6;
      if(FAILED(output.As(&output6)))continue;
      DXGI_OUTPUT_DESC1 d{};
      if(FAILED(output6->GetDesc1(&d)))continue;
      DEVMODEW mode{};mode.dmSize=sizeof(mode);
      EnumDisplaySettingsW(d.DeviceName,ENUM_CURRENT_SETTINGS,&mode);
      std::wcout << L" Output: " << d.DeviceName << L"; attached=" << d.AttachedToDesktop
        << L"; resolution=" << mode.dmPelsWidth << L"x" << mode.dmPelsHeight
        << L"; refresh=" << mode.dmDisplayFrequency << L"; bitsPerColor=" << d.BitsPerColor
        << L"; colorSpace=" << static_cast<int>(d.ColorSpace)
        << L"; HDR_PQ2020=" << (d.ColorSpace==DXGI_COLOR_SPACE_RGB_FULL_G2084_NONE_P2020)
        << L"; maxNits=" << d.MaxLuminance << L"; fullFrameNits=" << d.MaxFullFrameLuminance << L"\n";
    }
  }
  UINT paths=0,modes=0;
  if(GetDisplayConfigBufferSizes(QDC_ONLY_ACTIVE_PATHS,&paths,&modes))return 0;
  std::vector<DISPLAYCONFIG_PATH_INFO> p(paths);
  std::vector<DISPLAYCONFIG_MODE_INFO> m(modes);
  if(QueryDisplayConfig(QDC_ONLY_ACTIVE_PATHS,&paths,p.data(),&modes,m.data(),nullptr))return 0;
  std::wcout << L"Active display paths: " << paths << L"\n";
  for(UINT i=0;i<paths;++i) {
    DISPLAYCONFIG_TARGET_DEVICE_NAME n{};
    n.header.type=DISPLAYCONFIG_DEVICE_INFO_GET_TARGET_NAME;
    n.header.size=sizeof(n);n.header.adapterId=p[i].targetInfo.adapterId;n.header.id=p[i].targetInfo.id;
    DisplayConfigGetDeviceInfo(&n.header);
    DISPLAYCONFIG_GET_ADVANCED_COLOR_INFO c{};
    c.header.type=DISPLAYCONFIG_DEVICE_INFO_GET_ADVANCED_COLOR_INFO;
    c.header.size=sizeof(c);c.header.adapterId=p[i].targetInfo.adapterId;c.header.id=p[i].targetInfo.id;
    LONG cr=DisplayConfigGetDeviceInfo(&c.header);
    std::wcout << L" Target: " << n.monitorFriendlyDeviceName
      << L"; outputTechnology=" << static_cast<int>(n.outputTechnology)
      << L"; advancedColorQuery=" << cr << L"; advancedSupported=" << c.advancedColorSupported
      << L"; advancedEnabled=" << c.advancedColorEnabled << L"; wideColorEnforced=" << c.wideColorEnforced
      << L"; bitsPerChannel=" << c.bitsPerColorChannel << L"\n";
  }
  return 0;
}
