// Keyboard input in main; receiving in a second thread.
#include "net.hpp"
#include <iostream>
#include <string>
#include <thread>
#include <atomic>
int main(int argc, char** argv) {
  try {
    net::Runtime runtime;
    auto s = net::tcp_connect(argc > 1 ? argv[1] : "127.0.0.1", argc > 2 ? argv[2] : "6000");
    std::atomic<bool> running{true};
    std::thread receiver([&]{
      char buf[2048];
      for (;;) { auto n=net::recv_some(s.get(),buf,sizeof buf); if(n<=0) break; std::cout.write(buf,n); std::cout.flush(); }
      running=false; std::cout << "Disconnected\n" << std::flush;
    });
    std::string line;
    while (running && std::getline(std::cin,line)) {
      if (!running) break;
      if (line.size()>1024) { std::cerr << "Error: line too long\n"; continue; }
      auto msg=line+"\n";
      if (!net::send_all(s.get(),msg.data(),msg.size()) || line=="/quit") break;
    }
    net::shutdown_send(s.get()); receiver.join();
  } catch (const std::exception& e) { std::cerr << "Error: " << e.what() << '\n'; return 1; }
}
