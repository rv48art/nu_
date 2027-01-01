// SPDX-License-Identifier: MPL-2.0
// nu_ Portal userspace adapter. The pinned RVVM transport stays untouched.
// Use its Ethernet formatting, ARP, TCP state machine and event loop. Supply
// our own outbound policy, resolver and lifecycle, with no forwarded ports.
#ifdef _WIN32
#include <winsock2.h>
#include <ws2tcpip.h>
#else
#include <sys/socket.h>
#include <netdb.h>
#include <netinet/in.h>
#endif
#include "devices/tap_api.h"
#define tap_open rvvm_original_open
#define tap_send rvvm_original_send
#define tap_close rvvm_original_close
#define tap_portfwd rvvm_original_portfwd
#include "devices/tap_user.c"
#undef tap_open
#undef tap_send
#undef tap_close
#undef tap_portfwd

#define QUEUE_SIZE 8
typedef struct {
    uint8_t question[12+255+4];
    uint16_t length, port, type;
    char host[256];
} Query;
typedef struct {
    tap_dev_t adapter; // first member, released at the end of rvvm_original_close
    rvvm_thread_t *resolver;
    rvvm_event_t wake;
    bool stop;
    size_t read_at, count;
    Query queue[QUEUE_SIZE];
} Network;

// Apply the same restrictions to name results and directly addressed packets.
static bool public_address(const tap_dev_t *tap, const net_addr_t *addr)
{
    const uint8_t *ip=addr->ip;
    if(!tap_addr_allowed(tap,addr)||ip[0]>=224)return false;
    if(ip[0]==100&&ip[1]>=64&&ip[1]<=127)return false;
    if(ip[0]==192&&ip[1]==0&&(ip[2]==0||ip[2]==2))return false;
    if(ip[0]==192&&ip[1]==88&&ip[2]==99)return false;
    if(ip[0]==198&&(ip[1]==18||ip[1]==19||(ip[1]==51&&ip[2]==100)))return false;
    if(ip[0]==203&&ip[1]==0&&ip[2]==113)return false;
    return true;
}

// One standard uncompressed IN question. Ignore EDNS extensions. No raw
// datagrams or search suffixes are forwarded from the guest to the host.
static bool parse_question(Query *q,const uint8_t *p,size_t n)
{
    if(n<17||(p[2]&0xf8)||read_uint16_be_m(p+4)!=1)return false;
    size_t i=12, used=0;
    while(i<n&&p[i]){
        size_t len=p[i++];
        if(len>63||i+len>n||used+len+1>254)return false;
        for(size_t j=0;j<len;j++){
            unsigned char c=p[i++];
            if(!((c>='0'&&c<='9')||(c>='A'&&c<='Z')||
                 (c>='a'&&c<='z')||c=='-'||c=='_'))return false;
            q->host[used++]=(char)c;
        }
        q->host[used++]='.';
    }
    if(!used||i+5>n||i+5>sizeof(q->question)||read_uint16_be_m(p+i+3)!=1)return false;
    q->host[used]=0;
    q->type=read_uint16_be_m(p+i+1);
    q->length=(uint16_t)(i+5);
    memcpy(q->question,p,q->length);
    return true;
}

// A bounded queue keeps system DNS off both the virtual CPU and network poll
// thread. The resolver owns no guest pointers during a blocking getaddrinfo.
static void *resolver_loop(void *arg)
{
    Network *net=arg;
    tap_dev_t *tap=&net->adapter;
    for(;;){
        spin_lock(&tap->lock);
        if(net->stop){spin_unlock(&tap->lock);return NULL;}
        if(!net->count){
            spin_unlock(&tap->lock);
            rvvm_event_wait(&net->wake,RVVM_EVENT_INFINITE);
            continue;
        }
        Query q=net->queue[net->read_at];
        net->read_at=(net->read_at+1)%QUEUE_SIZE;
        net->count--;
        spin_unlock(&tap->lock);

        uint8_t frame[ETH2_HDR_SIZE+IPv4_HDR_SIZE+UDP_HDR_SIZE+512];
        uint8_t *answer=frame+ETH2_HDR_SIZE+IPv4_HDR_SIZE+UDP_HDR_SIZE;
        memcpy(answer,q.question,q.length);
        size_t n=q.length;
        unsigned count=0,rcode=0;
        if(q.type==1){
            struct addrinfo hints={0},*first=NULL;
            hints.ai_family=AF_INET;
            hints.ai_socktype=SOCK_STREAM;
            int err=getaddrinfo(q.host,NULL,&hints,&first);
            if(err)rcode=err==EAI_NONAME?3:2;
            else{
                for(struct addrinfo *it=first;it&&count<4;it=it->ai_next){
                    if(it->ai_family!=AF_INET||it->ai_addrlen<sizeof(struct sockaddr_in))continue;
                    net_addr_t addr={.type=NET_TYPE_IPV4};
                    memcpy(addr.ip,&((struct sockaddr_in*)it->ai_addr)->sin_addr,4);
                    if(!public_address(tap,&addr))continue;
                    // Compressed question name, type A, class IN, 30 second TTL.
                    static const uint8_t rr[]={0xc0,12,0,1,0,1,0,0,0,30,0,4};
                    memcpy(answer+n,rr,sizeof(rr));
                    memcpy(answer+n+sizeof(rr),addr.ip,4);
                    n+=sizeof(rr)+4;
                    count++;
                }
                freeaddrinfo(first);
            }
        }
        write_uint16_be_m(answer+2,0x8080|((q.question[2]&1)<<8)|rcode);
        write_uint16_be_m(answer+6,count);
        write_uint32_be_m(answer+8,0);
        spin_lock(&tap->lock);
        if(!net->stop){
            uint8_t *ip=create_eth_frame(tap,frame,ETH2_IPv4);
            uint8_t *udp=create_ipv4_frame(ip,n+UDP_HDR_SIZE,IP_PROTO_UDP,CLIENT_IP,GATEWAY_IP);
            create_udp_datagram(udp,n,q.port,53);
            udp_ipv4_checksum(ip,n);
            eth_send(tap,frame,ETH2_HDR_SIZE+IPv4_HDR_SIZE+UDP_HDR_SIZE+n);
        }
        spin_unlock(&tap->lock);
    }
}

bool tap_send(tap_dev_t *tap,const void *data,size_t size)
{
    if(size<ETH2_HDR_SIZE)return true;
    const uint8_t *frame=data,*ip=frame+ETH2_HDR_SIZE;
    size-=ETH2_HDR_SIZE;
    uint16_t ether_type=read_uint16_be_m(frame+12);
    if(ether_type==ETH2_ARP){
        if(size>=ARPv4_HDR_SIZE&&!memcmp(ip+24,GATEWAY_IP,4)){
            spin_lock(&tap->lock);
            handle_arp(tap,ip,size);
            spin_unlock(&tap->lock);
        }
        return true;
    }
    if(ether_type!=ETH2_IPv4||size<IPv4_HDR_SIZE||(ip[0]>>4)!=4)return true;
    size_t hlen=(ip[0]&15)*4,total=read_uint16_be_m(ip+2);
    if(hlen<IPv4_HDR_SIZE||total<hlen||total>size||
       (read_uint16_be_m(ip+6)&0x3fff)||memcmp(ip+12,CLIENT_IP,4))return true;
    const uint8_t *body=ip+hlen;
    size_t length=total-hlen;
    if(ip[9]==IP_PROTO_TCP&&length>=TCP_HDR_SIZE){
        size_t offset=(body[12]>>4)*4;
        if(offset<TCP_HDR_SIZE||offset>length)return true;
        net_addr_t src={.type=NET_TYPE_IPV4},dst={.type=NET_TYPE_IPV4};
        memcpy(src.ip,ip+12,4);
        memcpy(dst.ip,ip+16,4);
        if(public_address(tap,&dst))handle_tcp(tap,body,length,&dst,&src);
    }else if(ip[9]==IP_PROTO_UDP&&length>=UDP_HDR_SIZE&&!memcmp(ip+16,GATEWAY_IP,4)
             &&read_uint16_be_m(body+2)==53&&read_uint16_be_m(body+4)==length){
        Network *net=(Network*)tap;
        Query q={.port=read_uint16_be_m(body)};
        if(parse_question(&q,body+UDP_HDR_SIZE,length-UDP_HDR_SIZE)){
            spin_lock(&tap->lock);
            if(!net->stop&&net->count<QUEUE_SIZE){
                net->queue[(net->read_at+net->count)%QUEUE_SIZE]=q;
                net->count++;
                rvvm_event_wake(&net->wake);
            }
            spin_unlock(&tap->lock);
        }
    }
    return true;
}

bool tap_portfwd(tap_dev_t *tap,const char *rule)
{
    (void)tap;(void)rule;
    return false;
}

tap_dev_t *tap_open(void)
{
    Network *net=safe_new_obj(Network);
    tap_dev_t *tap=&net->adapter;
    tap->filt_lan=true;
    rvvm_randombytes(tap->mac,6);
    tap->mac[0]=(tap->mac[0]&0xfe)|2;
    tap->poll=net_poll_create();
    // RVVM uses an internal loopback pair to interrupt the poll thread at
    // shutdown. The temporary loopback listener closes during pair creation.
    net_event_t stop={.data=NULL};
    if(!tap->poll||!net_tcp_sockpair(tap->shut))goto fail;
    if(!net_poll_add(tap->poll,tap->shut[0],&stop))goto close_pair;
    rvvm_event_init(&net->wake);
    net->resolver=rvvm_thread_create_ex(resolver_loop,net,512*1024);
    if(!net->resolver)goto close_pair;
    hashmap_init(&tap->udp_ports,16);
    hashmap_init(&tap->icmp_ids,16);
    hashmap_init(&tap->tcp_map,16);
    return tap;
close_pair:
    net_sock_close(tap->shut[0]);
    net_sock_close(tap->shut[1]);
fail:
    if(tap->poll)net_poll_close(tap->poll);
    free(net);
    return NULL;
}

void tap_close(tap_dev_t *tap)
{
    Network *net=(Network*)tap;
    spin_lock(&tap->lock);
    net->stop=true;
    spin_unlock(&tap->lock);
    rvvm_event_wake(&net->wake);
    rvvm_thread_join(net->resolver);
    rvvm_original_close(tap);
}
