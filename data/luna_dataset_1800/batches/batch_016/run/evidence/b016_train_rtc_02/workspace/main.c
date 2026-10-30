#include <furi.h>
#include <furi_hal_rtc.h>

#define TAG "RtcLogConfig"

static const char* device_label(FuriHalRtcLogDevice device) {
    switch(device) {
    case FuriHalRtcLogDeviceUsart: return "USART";
    case FuriHalRtcLogDeviceLpuart: return "LPUART";
    case FuriHalRtcLogDeviceReserved: return "reserved";
    case FuriHalRtcLogDeviceNone: return "disabled";
    default: return "unknown";
    }
}

static const char* baud_label(FuriHalRtcLogBaudRate baud) {
    switch(baud) {
    case FuriHalRtcLogBaudRate230400: return "230400";
    case FuriHalRtcLogBaudRate9600: return "9600";
    case FuriHalRtcLogBaudRate38400: return "38400";
    case FuriHalRtcLogBaudRate57600: return "57600";
    case FuriHalRtcLogBaudRate115200: return "115200";
    case FuriHalRtcLogBaudRate460800: return "460800";
    case FuriHalRtcLogBaudRate921600: return "921600";
    case FuriHalRtcLogBaudRate1843200: return "1843200";
    default: return "unknown";
    }
}

int32_t b016_train_rtc_02_main(void* context) {
    UNUSED(context);
    const FuriHalRtcLogDevice device = furi_hal_rtc_get_log_device();
    const FuriHalRtcLogBaudRate baud = furi_hal_rtc_get_log_baud_rate();
    const uint8_t level = furi_hal_rtc_get_log_level();
    FURI_LOG_I(TAG, "Log device: %s", device_label(device));
    FURI_LOG_I(TAG, "Log baud: %s baud", baud_label(baud));
    FURI_LOG_I(TAG, "Raw log level: %u", (unsigned)level);
    return 0;
}
