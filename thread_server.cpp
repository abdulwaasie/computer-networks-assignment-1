// Thread-per-client echo server (corrected implementation for manual section 10.1).
#include "net.hpp"
#include <iostream>
#include <thread>
#include <mutex>
#include <atomic>
std::mutex log_mutex;
std::atomic<int> active{0};
void serve(net::Socket client) {
  { std::lock_guard<std::mutex> lock(log_mutex); std::cout << "Active clients: " << ++active << std::endl; }
  char buf[1024];
  for (;;) {
    auto n = net::recv_some(client.get(), buf, sizeof buf);
    if (n <= 0 || !net::send_all(client.get(), buf, static_cast<size_t>(n))) break;
  }
  { std::lock_guard<std::mutex> lock(log_mutex); std::cout << "Active clients: " << --active << std::endl; }
}
int main(int argc, char** argv) {
  try {
    net::Runtime runtime; auto listener = net::tcp_listen(argc > 1 ? argv[1] : "5000");
    std::cout << "Threaded echo server listening" << std::endl;
    for (;;) { net::Socket c(accept(listener.get(), nullptr, nullptr)); if (c.valid()) std::thread(serve, std::move(c)).detach(); }
  } catch (const std::exception& e) { std::cerr << e.what() << '\n'; return 1; }
}
