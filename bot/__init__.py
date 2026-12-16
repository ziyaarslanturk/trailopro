import socket

import urllib3.util.connection as _uc

# GitHub Actions çalıştırıcılarında IPv6 çıkışı yok ("Network is unreachable"); tüm istekler IPv4'e zorlanır.
_uc.allowed_gai_family = lambda: socket.AF_INET
