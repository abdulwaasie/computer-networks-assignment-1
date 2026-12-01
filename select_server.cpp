// Single-threaded select-based echo server.
#include "net.hpp"
#include <iostream>
#include <vector>
#include <algorithm>
int main(int argc, char** argv) {
  try {
    net::Runtime runtime; auto listener = net::tcp_listen(argc > 1 ? argv[1] : "5000");
    if (!net::selectable(listener.get())) throw std::runtime_error("Listener outside select range");
    std::vector<net::Socket> clients;
    std::cout << "Select echo server listening" << std::endl;
    for (;;) {
      fd_set ready; FD_ZERO(&ready); FD_SET(listener.get(), &ready); auto highest = listener.get();
      for (auto& c : clients) { FD_SET(c.get(), &ready); highest = std::max(highest, c.get()); }
      if (select(net::select_width(highest), &ready, nullptr, nullptr, nullptr) < 0) net::fail("select");
      for (auto it = clients.begin(); it != clients.end();) {
        if (!FD_ISSET(it->get(), &ready)) { ++it; continue; }
        char b[1024]; auto n = net::recv_some(it->get(), b, sizeof b);
        if (n <= 0 || !net::send_all(it->get(), b, static_cast<size_t>(n))) { it = clients.erase(it); std::cout << "Active clients: " << clients.size() << std::endl; }
        else ++it;
      }
      if (FD_ISSET(listener.get(), &ready)) {
        net::Socket c(accept(listener.get(), nullptr, nullptr));
        if (c.valid() && net::selectable(c.get()) && clients.size() < 60 && clients.size()+1 < FD_SETSIZE) { clients.push_back(std::move(c)); std::cout << "Active clients: " << clients.size() << std::endl; }
      }
    }
  } catch (const std::exception& e) { std::cerr << e.what() << '\n'; return 1; }
}
