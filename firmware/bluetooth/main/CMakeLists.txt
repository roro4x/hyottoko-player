idf_component_register(SRCS "main.c" "audio_source.c" "bt_pcm.c" "bt_control.c" "button.c" "audio_output.c" "playlist.c" "sample_rate.c" "playback_resume.c" "battery_monitor.c" "pairing_tone.c"
    INCLUDE_DIRS "." "../../third_party/minimp3"
    REQUIRES bt nvs_flash fatfs sdmmc esp_driver_spi esp_driver_gpio esp_timer esp_adc)
