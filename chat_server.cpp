// Multi-user chat: one select loop, one input buffer per connection.
#include "net.hpp"
#include <algorithm>
#include <iostream>
#include <vector>
#include <string>
struct Client { net::Socket socket; std::string name, inbuf; bool closed = false; };
constexpr size_t MAX_CLIENTS = 60, MAX_LINE = 1024;
std::vector<Client> clients;
unsigned long long next_user = 1;
void tell(Client& c, const std::string& text) {
  if (!c.closed && !net::send_all(c.socket.get(), text.data(), text.size())) c.closed = true;
}
void broadcast(const std::string& text, const Client* except = nullptr) {
  for (auto& c : clients) if (&c != except) tell(c, text);
}
bool used(const std::string& name, const Client* except = nullptr) {
  for (const auto& c : clients) if (!c.closed && &c != except && c.name == name) return true;
  return false;
}
bool valid_name(const std::string& name) {
  return !name.empty() && name.size() <= 16 && name.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_") == std::string::npos;
}
void handle(Client& c, const std::string& line) {
  if (line == "/quit") { tell(c, "Goodbye\n"); c.closed = true; }
  else if (line == "/who") {
    std::string names = "Users:"; for (const auto& x : clients) if (!x.closed) names += " " + x.name;
    tell(c, names + "\n");
  } else if (line == "/nick" || line.rfind("/nick ",0) == 0) {
    auto name = line.size() > 6 ? line.substr(6) : "";
    if (!valid_name(name)) tell(c, "Error: invalid name\n");
    else if (used(name, &c)) tell(c, "Error: that name is in use\n");
    else { auto old = c.name; c.name = name; broadcast(old + " is now " + name + "\n"); std::cout << old << " is now " << name << std::endl; }
  } else if (!line.empty() && line[0] == '/') tell(c, "Error: unknown command\n");
  else if (!line.empty()) { auto text = c.name + ": " + line + "\n"; broadcast(text, &c); std::cout << text << std::flush; }
}
void remove_closed() {
  // Repeat because a broadcast may discover another disconnected client.
  for (;;) {
    auto it = std::find_if(clients.begin(), clients.end(), [](const Client& c){return c.closed;});
    if (it == clients.end()) break;
    auto name = it->name; clients.erase(it); broadcast(name + " left\n"); std::cout << name << " left" << std::endl;
  }
}
int main(int argc, char** argv) {
  try {
    net::Runtime runtime; const char* port = argc > 1 ? argv[1] : "6000";
    auto listener = net::tcp_listen(port, 64);
    if (!net::selectable(listener.get())) throw std::runtime_error("Listener outside select range");
    std::cout << "Chat server on port " << port << " (60 clients, select)" << std::endl;
    for (;;) {
      fd_set ready; FD_ZERO(&ready); FD_SET(listener.get(), &ready); auto highest = listener.get();
      for (auto& c : clients) { FD_SET(c.socket.get(), &ready); highest = std::max(highest, c.socket.get()); }
      if (select(net::select_width(highest), &ready, nullptr, nullptr, nullptr) < 0) net::fail("select");
      // Process existing clients before accepting a new socket.
      for (auto& c : clients) {
        if (c.closed || !FD_ISSET(c.socket.get(), &ready)) continue;
        char buf[2048]; auto n = net::recv_some(c.socket.get(), buf, sizeof buf);
        if (n <= 0) { c.closed = true; continue; }
        c.inbuf.append(buf, static_cast<size_t>(n));
        size_t end;
        while (!c.closed && (end = c.inbuf.find('\n')) != std::string::npos) {
          auto line = c.inbuf.substr(0,end); c.inbuf.erase(0,end+1);
          if (!line.empty() && line.back() == '\r') line.pop_back();
          if (line.size() > MAX_LINE) { tell(c,"Error: line too long\n"); c.closed = true; break; }
          handle(c,line);
        }
        if (!c.closed && (c.inbuf.size() > MAX_LINE+1 || (c.inbuf.size() == MAX_LINE+1 && c.inbuf.back() != '\r'))) { tell(c,"Error: line too long\n"); c.closed = true; }
      }
      remove_closed();
      if (FD_ISSET(listener.get(), &ready)) {
        net::Socket s(accept(listener.get(), nullptr, nullptr));
        if (!s.valid()) continue;
        if (clients.size() >= MAX_CLIENTS || clients.size()+1 >= FD_SETSIZE || !net::selectable(s.get())) {
          const std::string msg="Error: server full\n"; net::send_all(s.get(),msg.data(),msg.size()); continue;
        }
        std::string name; do { name = "user" + std::to_string(next_user++); } while (used(name));
        clients.push_back({std::move(s),name,"",false});
        tell(clients.back(),"Welcome " + name + "! /nick NAME, /who, /quit\n");
        broadcast(name + " joined\n"); std::cout << name << " joined" << std::endl;
        remove_closed();
      }
    }
  } catch (const std::exception& e) { std::cerr << "Error: " << e.what() << '\n'; return 1; }
}
