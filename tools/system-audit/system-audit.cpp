#include <windows.h>
#include <powrprof.h>
#include <psapi.h>
#include <setupapi.h>
#include <dxgi1_6.h>
#include <d3d12.h>
#include <wrl/client.h>

#include <cstdint>
#include <cstdio>
#include <string>
#include <vector>

using Microsoft::WRL::ComPtr;

namespace {

std::wstring reg_string(HKEY root, const wchar_t* key, const wchar_t* value) {
  DWORD bytes = 0;
  if (RegGetValueW(root, key, value, RRF_RT_REG_SZ, nullptr, nullptr, &bytes) != ERROR_SUCCESS || bytes < sizeof(wchar_t)) return L"unavailable";
  std::vector<wchar_t> buffer(bytes / sizeof(wchar_t) + 1, L'\0');
  if (RegGetValueW(root, key, value, RRF_RT_REG_SZ, nullptr, buffer.data(), &bytes) != ERROR_SUCCESS) return L"unavailable";
  return buffer.data();
}

bool reg_dword(HKEY root, const wchar_t* key, const wchar_t* value, DWORD& result) {
  DWORD bytes = sizeof(result);
  return RegGetValueW(root, key, value, RRF_RT_REG_DWORD, nullptr, &result, &bytes) == ERROR_SUCCESS;
}

std::wstring hresult_text(HRESULT hr) {
  wchar_t buffer[16]{};
  swprintf_s(buffer, L"0x%08X", static_cast<unsigned>(hr));
  return buffer;
}

void print_windows_state() {
  constexpr auto current_version = L"SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion";
  wprintf(L"os_product=%ls\n", reg_string(HKEY_LOCAL_MACHINE, current_version, L"ProductName").c_str());
  wprintf(L"os_display_version=%ls\n", reg_string(HKEY_LOCAL_MACHINE, current_version, L"DisplayVersion").c_str());
  wprintf(L"os_build=%ls\n", reg_string(HKEY_LOCAL_MACHINE, current_version, L"CurrentBuildNumber").c_str());

  DWORD ubr = 0;
  if (reg_dword(HKEY_LOCAL_MACHINE, current_version, L"UBR", ubr)) wprintf(L"os_ubr=%lu\n", ubr);
  else wprintf(L"os_ubr=unavailable\n");

  constexpr auto graphics = L"SYSTEM\\CurrentControlSet\\Control\\GraphicsDrivers";
  DWORD hags = 0;
  DWORD hags_bytes = sizeof(hags);
  const LONG hags_status = RegGetValueW(HKEY_LOCAL_MACHINE, graphics, L"HwSchMode",
      RRF_RT_REG_DWORD, nullptr, &hags, &hags_bytes);
  if (hags_status == ERROR_SUCCESS) {
    const wchar_t* state = hags == 2 ? L"enabled" : (hags == 1 ? L"disabled" : L"other-value");
    wprintf(L"hags=%ls (HwSchMode=%lu)\n", state, hags);
  } else {
    wprintf(L"hags=%ls (registry_status=%ld)\n",
        hags_status == ERROR_FILE_NOT_FOUND ? L"not-configured" :
        (hags_status == ERROR_ACCESS_DENIED ? L"access-denied" : L"unavailable"), hags_status);
  }

  const auto cpu = reg_string(HKEY_LOCAL_MACHINE,
      L"HARDWARE\\DESCRIPTION\\System\\CentralProcessor\\0", L"ProcessorNameString");
  wprintf(L"cpu=%ls\n", cpu.c_str());

  MEMORYSTATUSEX memory{};
  memory.dwLength = sizeof(memory);
  if (GlobalMemoryStatusEx(&memory)) {
    wprintf(L"ram_total_mib=%llu\n", memory.ullTotalPhys / (1024 * 1024));
    wprintf(L"ram_available_mib=%llu\n", memory.ullAvailPhys / (1024 * 1024));
    wprintf(L"system_commit_percent=%lu\n", memory.dwMemoryLoad);
  } else {
    wprintf(L"ram=unavailable error=%lu\n", GetLastError());
  }

  GUID* scheme = nullptr;
  const DWORD power_status = PowerGetActiveScheme(nullptr, &scheme);
  if (power_status == ERROR_SUCCESS && scheme) {
    wchar_t guid[40]{};
    if (StringFromGUID2(*scheme, guid, ARRAYSIZE(guid))) wprintf(L"power_scheme_guid=%ls\n", guid);
    DWORD name_bytes = 0;
    const DWORD name_status = PowerReadFriendlyName(nullptr, scheme, nullptr, nullptr, nullptr, &name_bytes);
    if ((name_status == ERROR_MORE_DATA || name_status == ERROR_SUCCESS) && name_bytes >= sizeof(wchar_t)) {
      std::vector<wchar_t> name(name_bytes / sizeof(wchar_t) + 1, L'\0');
      if (PowerReadFriendlyName(nullptr, scheme, nullptr, nullptr, reinterpret_cast<BYTE*>(name.data()), &name_bytes) == ERROR_SUCCESS)
        wprintf(L"power_scheme_name=%ls\n", name.data());
      else wprintf(L"power_scheme_name=unavailable\n");
    } else wprintf(L"power_scheme_name=unavailable (query_status=%lu)\n", name_status);
    LocalFree(scheme);
  } else {
    wprintf(L"power_scheme=unavailable error=%lu\n", power_status);
  }

  SYSTEM_INFO system{};
  GetSystemInfo(&system);
  struct PagefileContext { DWORD page_size; } context{system.dwPageSize};
  const auto callback = [](PVOID opaque, PENUM_PAGE_FILE_INFORMATION info, LPCWSTR name) -> BOOL {
    const auto* ctx = static_cast<PagefileContext*>(opaque);
    const auto mib = [ctx](SIZE_T pages) -> unsigned long long {
      return (static_cast<unsigned long long>(pages) * ctx->page_size) / (1024 * 1024);
    };
    wprintf(L"pagefile_path=%ls allocated_mib=%llu in_use_mib=%llu peak_mib=%llu\n",
        name ? name : L"unknown", mib(info->TotalSize), mib(info->TotalInUse), mib(info->PeakUsage));
    return TRUE;
  };
  if (!EnumPageFilesW(callback, &context)) wprintf(L"pagefile=unavailable error=%lu\n", GetLastError());
}

void print_display_drivers() {
  constexpr GUID display_class = {0x4d36e968, 0xe325, 0x11ce, {0xbf, 0xc1, 0x08, 0x00, 0x2b, 0xe1, 0x03, 0x18}};
  HDEVINFO devices = SetupDiGetClassDevsW(&display_class, nullptr, nullptr, DIGCF_PRESENT);
  if (devices == INVALID_HANDLE_VALUE) {
    wprintf(L"display_driver_enum=unavailable error=%lu\n", GetLastError());
    return;
  }
  for (DWORD index = 0;; ++index) {
    SP_DEVINFO_DATA data{};
    data.cbSize = sizeof(data);
    if (!SetupDiEnumDeviceInfo(devices, index, &data)) {
      if (GetLastError() != ERROR_NO_MORE_ITEMS) wprintf(L"display_driver_enum=stopped error=%lu\n", GetLastError());
      break;
    }
    wchar_t class_key[MAX_PATH]{};
    DWORD reg_type = 0, required = 0;
    std::vector<wchar_t> hardware_ids(4096, L'\0');
    const BOOL has_hardware = SetupDiGetDeviceRegistryPropertyW(devices, &data, SPDRP_HARDWAREID,
        &reg_type, reinterpret_cast<PBYTE>(hardware_ids.data()), static_cast<DWORD>(hardware_ids.size() * sizeof(wchar_t)), &required);
    const BOOL has_class_key = SetupDiGetDeviceRegistryPropertyW(devices, &data, SPDRP_DRIVER,
        &reg_type, reinterpret_cast<PBYTE>(class_key), sizeof(class_key), &required);
    wprintf(L"display_driver_%lu_hardware_id=%ls\n", index, has_hardware ? hardware_ids.data() : L"unavailable");
    if (!has_class_key) {
      wprintf(L"display_driver_%lu_version=unavailable (SetupDi error=%lu)\n", index, GetLastError());
      continue;
    }
    wchar_t key[MAX_PATH * 2]{};
    swprintf_s(key, L"SYSTEM\\CurrentControlSet\\Control\\Class\\%ls", class_key);
    wprintf(L"display_driver_%lu_description=%ls\n", index, reg_string(HKEY_LOCAL_MACHINE, key, L"DriverDesc").c_str());
    wprintf(L"display_driver_%lu_provider=%ls\n", index, reg_string(HKEY_LOCAL_MACHINE, key, L"ProviderName").c_str());
    wprintf(L"display_driver_%lu_version=%ls\n", index, reg_string(HKEY_LOCAL_MACHINE, key, L"DriverVersion").c_str());
    wprintf(L"display_driver_%lu_date=%ls\n", index, reg_string(HKEY_LOCAL_MACHINE, key, L"DriverDate").c_str());
  }
  SetupDiDestroyDeviceInfoList(devices);
}

void print_adapters() {
  ComPtr<IDXGIFactory6> factory;
  HRESULT hr = CreateDXGIFactory2(0, IID_PPV_ARGS(&factory));
  if (FAILED(hr)) {
    wprintf(L"dxgi_factory=failed:%ls\n", hresult_text(hr).c_str());
    return;
  }

  bool found = false;
  for (UINT index = 0;; ++index) {
    ComPtr<IDXGIAdapter1> adapter;
    hr = factory->EnumAdapters1(index, &adapter);
    if (hr == DXGI_ERROR_NOT_FOUND) break;
    if (FAILED(hr)) {
      wprintf(L"adapter_%u=enumeration-failed:%ls\n", index, hresult_text(hr).c_str());
      continue;
    }
    found = true;

    DXGI_ADAPTER_DESC1 desc{};
    hr = adapter->GetDesc1(&desc);
    if (FAILED(hr)) {
      wprintf(L"adapter_%u=description-failed:%ls\n", index, hresult_text(hr).c_str());
      continue;
    }
    wprintf(L"adapter_%u_name=%ls\n", index, desc.Description);
    wprintf(L"adapter_%u_vendor_id=0x%04X\n", index, desc.VendorId);
    wprintf(L"adapter_%u_device_id=0x%04X\n", index, desc.DeviceId);
    wprintf(L"adapter_%u_luid=%08lX:%08lX\n", index,
        static_cast<unsigned long>(desc.AdapterLuid.HighPart), desc.AdapterLuid.LowPart);
    wprintf(L"adapter_%u_dedicated_vram_mib=%llu\n", index,
        static_cast<unsigned long long>(desc.DedicatedVideoMemory) / (1024 * 1024));
    wprintf(L"adapter_%u_software=%ls\n", index,
        (desc.Flags & DXGI_ADAPTER_FLAG_SOFTWARE) ? L"yes" : L"no");

    ComPtr<IDXGIAdapter3> adapter3;
    if (SUCCEEDED(adapter.As(&adapter3))) {
      for (const auto group : {DXGI_MEMORY_SEGMENT_GROUP_LOCAL, DXGI_MEMORY_SEGMENT_GROUP_NON_LOCAL}) {
        DXGI_QUERY_VIDEO_MEMORY_INFO info{};
        hr = adapter3->QueryVideoMemoryInfo(0, group, &info);
        const wchar_t* label = group == DXGI_MEMORY_SEGMENT_GROUP_LOCAL ? L"local" : L"nonlocal";
        if (SUCCEEDED(hr)) {
          wprintf(L"adapter_%u_%ls_budget_mib=%llu\n", index, label, static_cast<unsigned long long>(info.Budget) / (1024 * 1024));
          wprintf(L"adapter_%u_%ls_current_usage_mib=%llu\n", index, label, static_cast<unsigned long long>(info.CurrentUsage) / (1024 * 1024));
        } else {
          wprintf(L"adapter_%u_%ls_memory_query=failed:%ls\n", index, label, hresult_text(hr).c_str());
        }
      }
    } else {
      wprintf(L"adapter_%u_video_memory_budget=unavailable\n", index);
    }

    ComPtr<ID3D12Device> device;
    hr = D3D12CreateDevice(adapter.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&device));
    if (FAILED(hr)) {
      wprintf(L"adapter_%u_d3d12=unavailable:%ls\n", index, hresult_text(hr).c_str());
      continue;
    }
    wprintf(L"adapter_%u_d3d12=available\n", index);

    D3D12_FEATURE_DATA_D3D12_OPTIONS7 options7{};
    hr = device->CheckFeatureSupport(D3D12_FEATURE_D3D12_OPTIONS7, &options7, sizeof(options7));
    if (SUCCEEDED(hr)) wprintf(L"adapter_%u_mesh_shader_tier=%u\n", index, static_cast<unsigned>(options7.MeshShaderTier));
    else wprintf(L"adapter_%u_mesh_shader_tier=unavailable:%ls\n", index, hresult_text(hr).c_str());

    D3D12_FEATURE_DATA_D3D12_OPTIONS1 options1{};
    hr = device->CheckFeatureSupport(D3D12_FEATURE_D3D12_OPTIONS1, &options1, sizeof(options1));
    if (SUCCEEDED(hr)) {
      wprintf(L"adapter_%u_wave_lanes_min=%u\n", index, options1.WaveLaneCountMin);
      wprintf(L"adapter_%u_wave_lanes_max=%u\n", index, options1.WaveLaneCountMax);
    } else wprintf(L"adapter_%u_wave_lanes=unavailable:%ls\n", index, hresult_text(hr).c_str());

    D3D12_FEATURE_DATA_SHADER_MODEL shader{};
    const D3D_SHADER_MODEL candidates[] = {
      D3D_SHADER_MODEL_6_7, D3D_SHADER_MODEL_6_6, D3D_SHADER_MODEL_6_5,
      D3D_SHADER_MODEL_6_4, D3D_SHADER_MODEL_6_3, D3D_SHADER_MODEL_6_2,
      D3D_SHADER_MODEL_6_1, D3D_SHADER_MODEL_6_0, D3D_SHADER_MODEL_5_1
    };
    bool shader_model_found = false;
    for (const auto candidate : candidates) {
      shader.HighestShaderModel = candidate;
      hr = device->CheckFeatureSupport(D3D12_FEATURE_SHADER_MODEL, &shader, sizeof(shader));
      if (SUCCEEDED(hr)) {
        wprintf(L"adapter_%u_highest_shader_model=%u.%u\n", index,
            (static_cast<unsigned>(shader.HighestShaderModel) >> 4) & 0xF,
            static_cast<unsigned>(shader.HighestShaderModel) & 0xF);
        shader_model_found = true;
        break;
      }
    }
    if (!shader_model_found) wprintf(L"adapter_%u_highest_shader_model=unavailable:%ls\n", index, hresult_text(hr).c_str());
  }

  if (!found) wprintf(L"adapters=none\n");
  wprintf(L"pcie_link=not-exposed-by-dxgi; measure-under-load-with-GPU-Z\n");
}

}  // namespace

int wmain() {
  wprintf(L"# GambiarraLauncher Windows system audit (read-only)\n");
  print_windows_state();
  print_display_drivers();
  print_adapters();
  wprintf(L"# MMAgent compression state is not exposed by this Win32 probe.\n");
  return 0;
}
