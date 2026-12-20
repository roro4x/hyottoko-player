#pragma once
#include <stdint.h>
#include <stddef.h>
typedef int esp_err_t;
#define ESP_OK 0
#define ESP_ERR_INVALID_STATE 1
#define ESP_ERR_NOT_SUPPORTED 2
#define ESP_ERR_INVALID_RESPONSE 3
#define ESP_ERR_TIMEOUT 4
#define ESP_FAIL 5
#define GPIO_MODE_OUTPUT 1
typedef struct {uint64_t pin_bit_mask;int mode;} gpio_config_t;
esp_err_t gpio_set_level(int pin,int value);
esp_err_t gpio_config(const gpio_config_t *cfg);
typedef int adc_unit_t;
typedef int adc_channel_t;
#define ADC_UNIT_1 0
#define ADC_CHANNEL_3 3
#define ADC_ATTEN_DB_12 3
#define ADC_BITWIDTH_12 12
typedef void *adc_oneshot_unit_handle_t;
typedef void *adc_cali_handle_t;
typedef struct {int unit_id;} adc_oneshot_unit_init_cfg_t;
typedef struct {int atten,bitwidth;} adc_oneshot_chan_cfg_t;
typedef struct {int unit_id,atten,bitwidth;uint32_t default_vref;} adc_cali_line_fitting_config_t;
typedef enum {ADC_CALI_LINE_FITTING_EFUSE_VAL_EFUSE_VREF=0,ADC_CALI_LINE_FITTING_EFUSE_VAL_EFUSE_TP=1,ADC_CALI_LINE_FITTING_EFUSE_VAL_DEFAULT_VREF=2} adc_cali_line_fitting_efuse_val_t;
esp_err_t adc_oneshot_io_to_channel(int,adc_unit_t *,adc_channel_t *);
esp_err_t adc_cali_scheme_line_fitting_check_efuse(adc_cali_line_fitting_efuse_val_t *);
esp_err_t adc_cali_create_scheme_line_fitting(const adc_cali_line_fitting_config_t *,adc_cali_handle_t *);
esp_err_t adc_cali_delete_scheme_line_fitting(adc_cali_handle_t);
esp_err_t adc_oneshot_new_unit(const adc_oneshot_unit_init_cfg_t *,adc_oneshot_unit_handle_t *);
esp_err_t adc_oneshot_del_unit(adc_oneshot_unit_handle_t);
esp_err_t adc_oneshot_config_channel(adc_oneshot_unit_handle_t,int,const adc_oneshot_chan_cfg_t *);
esp_err_t adc_oneshot_read(adc_oneshot_unit_handle_t,int,int *);
esp_err_t adc_cali_raw_to_voltage(adc_cali_handle_t,int,int *);
