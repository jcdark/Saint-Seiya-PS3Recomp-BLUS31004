/* Switch: sem lista de placas de rede. */
struct ifaddrs { struct ifaddrs* ifa_next; char* ifa_name; unsigned ifa_flags; struct sockaddr *ifa_addr, *ifa_netmask; };
static inline int getifaddrs(struct ifaddrs** p) { *p = 0; return -1; }
static inline void freeifaddrs(struct ifaddrs* p) { (void)p; }
