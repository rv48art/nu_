// SPDX-License-Identifier: GPL-3.0-or-later
// nu_ Portal. The guest sees read-only system and private data volumes, UART, clock and framebuffer.
// A userspace virtual NIC exposes outbound Internet TCP and system name resolution.
// No Android files, forwarded ports, debugger or JIT.
#include "engine.h"
#include <stdatomic.h>
#include <stdlib.h>
#include <string.h>
#include <rvvm/rvvm.h>
#include <rvvm/rvvm_board.h>
#include <rvvm/rvvm_blk.h>
#include <rvvm/rvvm_fb.h>
#include "devices/ns16550a.h"
#include "devices/rtl8169.h"
#if defined(_WIN32)
#include <windows.h>
#else
#include <sys/mman.h>
#endif

#define QUEUE 32768U
typedef struct {
    _Atomic uint32_t in,out;
    unsigned char bytes[QUEUE];
} Queue;
struct Portal {
    rvvm_machine_t *machine;
    chardev_t uart;
    Queue tx,rx;
    void *video;
};
static size_t available(Queue *q){
    return (atomic_load(&q->in)-atomic_load(&q->out))&(QUEUE-1);
}
static size_t get(Queue *q,void *data,size_t size){
    uint32_t j=atomic_load(&q->out);
    size_t n=available(q);
    if(n>size)n=size;
    for(size_t i=0;i<n;i++)((unsigned char *)data)[i]=q->bytes[(j+i)&(QUEUE-1)];
    atomic_store(&q->out,(j+n)&(QUEUE-1));
    return n;
}
static bool put(Queue *q,const void *data,size_t size){
    if(!size||size>QUEUE-1-available(q))return false;
    uint32_t j=atomic_load(&q->in);
    for(size_t i=0;i<size;i++)q->bytes[(j+i)&(QUEUE-1)]=((const unsigned char *)data)[i];
    atomic_store(&q->in,(j+size)&(QUEUE-1));
    return true;
}
static uint32_t uart_poll(chardev_t *d){
    Portal *vm=d->data;
    return CHARDEV_TX | (available(&vm->rx)?CHARDEV_RX:0);
}
static size_t uart_read(chardev_t *d,void *data,size_t len){
    Portal *vm=d->data;
    return get(&vm->rx,data,len);
}
static size_t uart_write(chardev_t *d,const void *data,size_t len){
    Portal *vm=d->data;
    // A slow reader may lose diagnostic output. It must not stall the guest.
    put(&vm->tx,data,len);
    return len;
}
static void uart_update(chardev_t *d){
    if(uart_poll(d)&CHARDEV_RX)chardev_notify(d,CHARDEV_RX);
}
void portal_stop(Portal *vm){
    if(!vm)return;
    if(vm->machine){
        rvvm_pause_machine(vm->machine);
        rvvm_free_machine(vm->machine);
    }
    if(vm->video){
#if defined(_WIN32)
        VirtualFree(vm->video,0,MEM_RELEASE);
#else
        munmap(vm->video,VIEW_SIZE);
#endif
    }
    free(vm);
}
Portal *portal_boot(const char *firmware,const char *image,const char *rom,const char *store){
    if(!firmware||!image||!rom||!store)return NULL;
    Portal *vm=calloc(1,sizeof(*vm));
    if(!vm)return NULL;
    vm->machine=rvvm_create_machine(192U<<20,1,"rv64");
    if(!vm->machine)goto failed;
    rvvm_set_opt(vm->machine,RVVM_OPT_JIT,0);
    rvvm_set_opt(vm->machine,RVVM_OPT_MAX_CPU_CENT,95);
    if(!rvvm_board_riscv_virt_init(vm->machine,false))goto failed;
    vm->uart=(chardev_t){
        .data=vm,.poll=uart_poll,.read=uart_read,.write=uart_write,.update=uart_update
    };
    if(!ns16550a_init_auto(vm->machine,&vm->uart))goto failed;
#if defined(_WIN32)
    vm->video=VirtualAlloc(NULL,VIEW_SIZE,MEM_COMMIT|MEM_RESERVE,PAGE_READWRITE);
#else
    vm->video=mmap(NULL,VIEW_SIZE,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    if(vm->video==MAP_FAILED)vm->video=NULL;
#endif
    if(!vm->video)goto failed;
    rvvm_fb_t fb={.buffer=vm->video,.width=VIEW_W,.height=VIEW_H,.format=RVVM_RGB_XRGB8888};
    rvvm_fbdev_t *dev=rvvm_fbdev_init();
    if(!dev)goto failed;
    if(!rvvm_fbdev_set_vram(dev,vm->video,VIEW_SIZE)||!rvvm_fbdev_set_scanout(dev,&fb)){
        rvvm_fbdev_dec_ref(dev);
        goto failed;
    }
    if(!rvvm_simplefb_init(vm->machine,dev,0x18000000UL))goto failed;
    rvvm_blk_dev_t *system=rvvm_blk_open(rom,"raw",RVVM_BLK_READ);
    if(!system||!rvvm_nvme_init(vm->machine,system,-1))goto failed;
    rvvm_blk_dev_t *data=rvvm_blk_open(store,"raw",RVVM_BLK_RW);
    if(!data||!rvvm_nvme_init(vm->machine,data,-1))goto failed;
    // Attach after both NVMe volumes so their PCI discovery order stays fixed.
    // If the host cannot initialize networking, init still offers local files.
    (void)rtl8169_init_auto(vm->machine);
    if(!rvvm_load_firmware(vm->machine,firmware)||!rvvm_load_kernel(vm->machine,image))goto failed;
    rvvm_set_cmdline(vm->machine,"console=ttyS0,115200 earlycon=uart8250,mmio,0x10000000 loglevel=5 root=/dev/nvme0n1 rootwait=10 rootfstype=squashfs ro init=/init panic=-1");
    if(!rvvm_start_machine(vm->machine))goto failed;
    return vm;
failed:
    portal_stop(vm);
    return NULL;
}
bool portal_live(Portal *vm){
    return vm && rvvm_machine_powered(vm->machine);
}
bool portal_pause(Portal *vm,bool pause){
    if(!portal_live(vm))return false;
    if(pause==!rvvm_machine_running(vm->machine))return true;
    return pause?rvvm_pause_machine(vm->machine):rvvm_start_machine(vm->machine);
}
bool portal_input(Portal *vm,const char *bytes,size_t count){
    return vm && count<=2048 && put(&vm->rx,bytes,count);
}
size_t portal_log(Portal *vm,char *bytes,size_t limit){
    return vm?get(&vm->tx,bytes,limit):0;
}
const uint32_t *portal_pixels(Portal *vm){
    return vm?vm->video:NULL;
}
