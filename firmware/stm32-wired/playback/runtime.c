/* SPDX-License-Identifier: BSD-3-Clause */
#include <stddef.h>
#include <stdint.h>
/* Minimal freestanding byte routines; memset is provided by codec backend. */
void *memcpy(void *dst,const void *src,size_t count) {
    unsigned char *d=dst;const unsigned char *s=src;
    for(size_t i=0;i<count;i++)d[i]=s[i];
    return dst;
}
int memcmp(const void *a,const void *b,size_t count) {
    const unsigned char *x=a,*y=b;
    for(size_t i=0;i<count;i++)if(x[i]!=y[i])return (int)x[i]-(int)y[i];
    return 0;
}
size_t strlen(const char *s) {size_t n=0;while(s[n])n++;return n;}
char *strchr(const char *s,int c) {
    do {if((unsigned char)*s==(unsigned char)c)return (char *)s;}while(*s++);return NULL;
}

void *memmove(void *dst,const void *src,size_t n) {
    unsigned char *d=dst;const unsigned char *s=src;
    if((uintptr_t)d<(uintptr_t)s) {for(size_t i=0;i<n;i++)d[i]=s[i];}
    else {while(n){n--;d[n]=s[n];}}
    return dst;
}
