/* SPDX-License-Identifier: BSD-3-Clause */
#include "pcm_queue.h"
#include <pthread.h>
#include <assert.h>
#include <stdio.h>
#include <sched.h>
static hy_pcm_queue queue;
static void *producer(void *unused) {
    (void)unused;int16_t data[HY_PCM_WORDS];
    for(unsigned block=0;block<20000;block++) {
        for(unsigned i=0;i<HY_PCM_WORDS;i++)data[i]=(int16_t)(block*17u+i);
        while(!hy_pcm_queue_push(&queue,data,HY_PCM_FRAMES,2))sched_yield();
    }
    return 0;
}
static void *consumer(void *unused) {
    (void)unused;
    for(unsigned block=0;block<20000;block++) {
        unsigned frames;const int16_t *p;
        while(!(p=hy_pcm_queue_front(&queue,&frames)))sched_yield();
        assert(frames==HY_PCM_FRAMES);
        for(unsigned i=0;i<HY_PCM_WORDS;i++)assert(p[i]==(int16_t)(block*17u+i));
        assert(hy_pcm_queue_release(&queue));
    }
    return 0;
}
int main(void) {
    int16_t data[HY_PCM_WORDS];unsigned frames=99;hy_pcm_queue_init(&queue);
    assert(!hy_pcm_queue_front(&queue,&frames)&&frames==0&&!hy_pcm_queue_release(&queue));
    for(unsigned i=0;i<HY_PCM_WORDS;i++)data[i]=(int16_t)(i-200);
    assert(!hy_pcm_queue_push(0,data,1,1)&&!hy_pcm_queue_push(&queue,0,1,1));
    assert(!hy_pcm_queue_push(&queue,data,0,1)&&!hy_pcm_queue_push(&queue,data,257,1));
    assert(!hy_pcm_queue_push(&queue,data,1,0)&&!hy_pcm_queue_push(&queue,data,1,3));
    for(unsigned c=1;c<=2;c++)for(unsigned n=1;n<=HY_PCM_FRAMES;n++) {
        assert(hy_pcm_queue_push(&queue,data,n,c));
        const int16_t *p=hy_pcm_queue_front(&queue,&frames);assert(p&&frames==n);
        for(unsigned i=0;i<HY_PCM_FRAMES;i++)for(unsigned ch=0;ch<2;ch++)
            assert(p[2*i+ch]==(i<n?data[i*c+(c==2?ch:0)]:0));
        assert(hy_pcm_queue_front(&queue,&frames)==p&&hy_pcm_queue_count(&queue)==1);
        assert(hy_pcm_queue_release(&queue)&&hy_pcm_queue_count(&queue)==0);
    }
    hy_pcm_queue_init(&queue);
    atomic_store(&queue.written,UINT32_MAX-3);atomic_store(&queue.read,UINT32_MAX-3);
    for(unsigned i=0;i<HY_PCM_BLOCKS;i++) {data[0]=(int16_t)i;assert(hy_pcm_queue_push(&queue,data,1,1));}
    assert(hy_pcm_queue_count(&queue)==HY_PCM_BLOCKS&&!hy_pcm_queue_push(&queue,data,1,1));
    for(unsigned i=0;i<HY_PCM_BLOCKS;i++) {
        const int16_t *p=hy_pcm_queue_front(&queue,&frames);assert(p&&p[0]==(int16_t)i&&frames==1);
        assert(hy_pcm_queue_release(&queue));
    }
    assert(!hy_pcm_queue_count(&queue));
    hy_pcm_queue_init(&queue);pthread_t a,b;
    assert(!pthread_create(&a,0,producer,0)&&!pthread_create(&b,0,consumer,0));
    assert(!pthread_join(a,0)&&!pthread_join(b,0)&&!hy_pcm_queue_count(&queue));
    puts("PCM queue PASS:512 mono/stereo lengths, full/empty, index wrap, invalid input,20000 concurrent blocks");
    return 0;
}
