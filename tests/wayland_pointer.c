/* A virtual pointer for isolated nested desktop tests; refuses the live runtime. */
#include <wayland-client.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

static const struct wl_interface pointer_interface;
static const struct wl_interface *create_types[]={&wl_seat_interface,&pointer_interface};
static const struct wl_message manager_methods[]={{"create_virtual_pointer","?on",create_types},{"destroy","",NULL}};
static const struct wl_interface manager_interface={"zwlr_virtual_pointer_manager_v1",1,2,manager_methods,0,NULL};
static const struct wl_message pointer_methods[]={
    {"motion","uff",NULL},{"motion_absolute","uuuuu",NULL},{"button","uuu",NULL},
    {"axis","uuf",NULL},{"frame","",NULL},{"axis_source","u",NULL},
    {"axis_stop","uu",NULL},{"axis_discrete","uufi",NULL},{"destroy","",NULL}};
static const struct wl_interface pointer_interface={"zwlr_virtual_pointer_v1",1,9,pointer_methods,0,NULL};
static struct wl_proxy *manager;
static void global(void *data,struct wl_registry *registry,uint32_t name,const char *interface,uint32_t version) {
    (void)data;(void)version;
    if(!strcmp(interface,manager_interface.name))manager=wl_registry_bind(registry,name,&manager_interface,1);
}
static void removed(void *data,struct wl_registry *registry,uint32_t name) {(void)data;(void)registry;(void)name;}
static const struct wl_registry_listener listener={global,removed};
int main(int argc,char **argv) {
    const char *runtime=getenv("XDG_RUNTIME_DIR"),*display=getenv("WAYLAND_DISPLAY");
    if((argc!=6 && argc!=8) || !runtime || strncmp(runtime,"/tmp/mqa-",9) || strlen(runtime)<5 || strcmp(runtime+strlen(runtime)-4,"/run") || !display || strncmp(display,"wayland-",8)) {
        fprintf(stderr,"Usage in an isolated mqa runtime: pointer click|move x y width height\n");return 2;
    }
    struct wl_display *connection=wl_display_connect(NULL);if(!connection)return 3;
    struct wl_registry *registry=wl_display_get_registry(connection);
    wl_registry_add_listener(registry,&listener,NULL);wl_display_roundtrip(connection);
    if(!manager)return 4;
    struct wl_proxy *pointer=wl_proxy_marshal_flags(manager,0,&pointer_interface,1,0,NULL,NULL);
    struct timespec now;clock_gettime(CLOCK_MONOTONIC,&now);uint32_t ms=(uint32_t)(now.tv_sec*1000+now.tv_nsec/1000000);
    if(strcmp(argv[1],"click-current"))wl_proxy_marshal_flags(pointer,1,NULL,1,0,ms,(uint32_t)atoi(argv[2]),(uint32_t)atoi(argv[3]),(uint32_t)atoi(argv[4]),(uint32_t)atoi(argv[5]));
    wl_proxy_marshal_flags(pointer,4,NULL,1,0);wl_display_roundtrip(connection);usleep(60000);
    if(!strcmp(argv[1],"click-current") || !strcmp(argv[1],"click") || !strcmp(argv[1],"click-settled") || !strcmp(argv[1],"drag-slow") || !strcmp(argv[1],"drag") || !strcmp(argv[1],"right") || !strcmp(argv[1],"middle") || !strcmp(argv[1],"double")) {
        uint32_t button=!strcmp(argv[1],"right")?0x111u:!strcmp(argv[1],"middle")?0x112u:0x110u;
        wl_proxy_marshal_flags(pointer,2,NULL,1,0,ms+60,button,1u);wl_proxy_marshal_flags(pointer,4,NULL,1,0);wl_display_roundtrip(connection);usleep(60000);
        if((!strcmp(argv[1],"drag") || !strcmp(argv[1],"drag-slow")) && argc==8) {
            for(int step=1;step<=10;step++) {
                uint32_t x=(uint32_t)(atoi(argv[2])+(atoi(argv[6])-atoi(argv[2]))*step/10);
                uint32_t y=(uint32_t)(atoi(argv[3])+(atoi(argv[7])-atoi(argv[3]))*step/10);
                wl_proxy_marshal_flags(pointer,1,NULL,1,0,ms+60+step*30,x,y,(uint32_t)atoi(argv[4]),(uint32_t)atoi(argv[5]));
                wl_proxy_marshal_flags(pointer,4,NULL,1,0);wl_display_roundtrip(connection);usleep(!strcmp(argv[1],"drag-slow") ? 100000 : 30000);
            }
        }
        if(!strcmp(argv[1],"drag-slow"))usleep(350000);
        wl_proxy_marshal_flags(pointer,2,NULL,1,0,ms+(!strcmp(argv[1],"drag-slow") ? 1500 : !strcmp(argv[1],"drag") ? 400 : 120),button,0u);wl_proxy_marshal_flags(pointer,4,NULL,1,0);wl_display_roundtrip(connection);usleep(60000);
    }
    if(!strcmp(argv[1],"double")) {
        wl_proxy_marshal_flags(pointer,2,NULL,1,0,ms+180,0x110u,1u);wl_proxy_marshal_flags(pointer,4,NULL,1,0);wl_display_roundtrip(connection);usleep(60000);
        wl_proxy_marshal_flags(pointer,2,NULL,1,0,ms+240,0x110u,0u);wl_proxy_marshal_flags(pointer,4,NULL,1,0);wl_display_roundtrip(connection);usleep(60000);
    }
    /* Keep the device alive until Qt consumes its release/tap event. */
    if(!strcmp(argv[1],"click-settled"))usleep(1000000);
    wl_proxy_marshal_flags(pointer,8,NULL,1,WL_MARSHAL_FLAG_DESTROY);
    wl_proxy_marshal_flags(manager,1,NULL,1,WL_MARSHAL_FLAG_DESTROY);
    wl_display_roundtrip(connection);wl_registry_destroy(registry);wl_display_disconnect(connection);return 0;
}
