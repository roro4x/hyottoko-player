#ifndef HY_UI_GPIO_STUB
#define HY_UI_GPIO_STUB
#include <stdint.h>
typedef struct {uint32_t MODER,OTYPER,OSPEEDR,PUPDR,IDR,ODR,BSRR;} gpio_stub;
extern gpio_stub hy_test_gpio;
#define GPIOC (&hy_test_gpio)
#endif
