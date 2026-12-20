/* SPDX-License-Identifier: BSD-3-Clause */
/* Compile with frozen header and renamed core symbols. Opaque wrapper keeps
 * independent state layouts valid when the optimized history uses floats. */
#include "sample_rate.h"
bool reference_init(void *s,unsigned rate,unsigned channels){return sample_rate_init(s,rate,channels);}
size_t reference_process(void *s,const int16_t *in,size_t frames,size_t *used,int16_t *out,size_t cap,bool end){return sample_rate_process(s,in,frames,used,out,cap,end);}
bool reference_finished(const void *s){return sample_rate_finished(s);}
