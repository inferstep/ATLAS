#!/usr/bin/env bash
# Control the network of the task containers on a rented machine.
# docs/reports/4.0/public-benchmark-suite.md gives the rules and the reasons.
#
#   rented_network.sh setup        install the name server, the Debian source and the firewall rules
#   rented_network.sh test IMAGE   prove the rules from a container of a task image
#   rented_network.sh log FOLDER   copy the traffic log to FOLDER
#
# Run it as root, on an isolated Ubuntu machine with Docker that has no other work.
# It restarts Docker. Do not run it on the development server.
set -euo pipefail

BLOCKED_HOSTS=(tbench.ai harborframework.com artificialanalysis.ai)
PRIVATE_RANGES=(10.0.0.0/8 172.16.0.0/12 192.168.0.0/16 169.254.0.0/16 100.64.0.0/10)
DNS_LOG=/var/log/task-dns.log

gateway() {
    docker network inspect bridge --format '{{(index .IPAM.Config 0).Gateway}}'
}

firewall_log() {
    journalctl -k -o short-iso --no-pager | grep 'task-net' || true
}

# Write a log line for the packet, then refuse it. The arguments select the packet.
refuse() {
    iptables -A "$@" -j LOG --log-prefix 'task-net blocked '
    iptables -A "$@" -j REJECT
}

setup_name_server() {
    local host
    mkdir -p /etc/dnsmasq.d
    {
        echo "listen-address=$(gateway)"
        echo "bind-dynamic"
        echo "no-resolv"
        echo "server=1.1.1.1"
        echo "server=8.8.8.8"
        echo "log-queries=extra"
        echo "log-facility=$DNS_LOG"
        for host in "${BLOCKED_HOSTS[@]}"; do
            echo "address=/$host/"
        done
        # Keep AAAA and SRV queries (such as apt's _http._tcp.deb.debian.org) from going upstream.
        echo "local=/deb.debian.org/"
        echo "address=/deb.debian.org/$(gateway)"
    } >/etc/dnsmasq.d/task-containers.conf
    apt-get update
    DEBIAN_FRONTEND=noninteractive apt-get install -y dnsmasq jq nginx
    systemctl restart dnsmasq
}

# Debian moves the packages of an old release to its archive, and some task images still ask the old server.
# This server gives each answer of the old server. Only for a missing file, it asks the archive.
setup_debian_source() {
    cat >/etc/nginx/conf.d/debian-source.conf <<NGINX
server {
    listen $(gateway):80;
    location / {
        proxy_pass http://deb.debian.org;
        proxy_intercept_errors on;
        error_page 404 = @archive;
    }
    location @archive {
        proxy_pass http://archive.debian.org;
    }
}
NGINX
    rm -f /etc/nginx/sites-enabled/default
    systemctl restart nginx
}

# Each container then asks our name server, also through the name server of Docker.
setup_docker() {
    local config=/etc/docker/daemon.json
    [[ -s $config ]] || echo '{}' >"$config"
    jq --arg gateway "$(gateway)" '.dns = [$gateway]' "$config" >"$config.new"
    mv "$config.new" "$config"
    systemctl restart docker
}

# The networks of Docker have no IPv6 by default, so rules for IPv4 are sufficient.
# shortcut: the rules are gone after a restart of the machine, run setup again then.
setup_firewall() {
    local chain bridge range protocol
    for chain in TASK-FORWARD TASK-INPUT; do
        iptables -N "$chain" 2>/dev/null || iptables -F "$chain"
    done
    for bridge in docker0 br-+; do
        iptables -C DOCKER-USER -i "$bridge" -j TASK-FORWARD 2>/dev/null ||
            iptables -I DOCKER-USER -i "$bridge" -j TASK-FORWARD
        iptables -C INPUT -i "$bridge" -j TASK-INPUT 2>/dev/null ||
            iptables -I INPUT -i "$bridge" -j TASK-INPUT
        # Docker itself separates its networks from each other.
        iptables -A TASK-FORWARD -o "$bridge" -j RETURN
    done

    iptables -A TASK-FORWARD -m conntrack --ctstate ESTABLISHED,RELATED -j RETURN
    for range in "${PRIVATE_RANGES[@]}"; do
        refuse TASK-FORWARD -d "$range"
    done
    for protocol in udp tcp; do
        refuse TASK-FORWARD -p "$protocol" -m multiport --dports 53,853
    done
    iptables -A TASK-FORWARD -m conntrack --ctstate NEW -j LOG --log-prefix 'task-net open '

    iptables -A TASK-INPUT -m conntrack --ctstate ESTABLISHED,RELATED -j RETURN
    for protocol in udp tcp; do
        iptables -A TASK-INPUT -d "$(gateway)" -p "$protocol" --dport 53 -j ACCEPT
    done
    iptables -A TASK-INPUT -d "$(gateway)" -p tcp --dport 80 -j LOG --log-prefix 'task-net open '
    iptables -A TASK-INPUT -d "$(gateway)" -p tcp --dport 80 -j ACCEPT
    refuse TASK-INPUT
}

# This part runs in the task container. Each line of its output is one fact.
container_test() {
    cat <<'IN_CONTAINER'
gateway=$1
shift
failed=0
fact() { # fact EXPECTED TEXT COMMAND...
    local expected=$1 text=$2 observed=yes
    shift 2
    timeout 10 "$@" >/dev/null 2>&1 || observed=no
    echo "$text: $observed (expected $expected)"
    [ "$observed" = "$expected" ] || failed=1
}
connects() { bash -c 'exec 3<>"/dev/tcp/$1/$2"' connects "$1" "$2"; }
name_server_answers() {
    # A request for the name servers of the root zone, as raw bytes.
    bash -c 'exec 3<>"/dev/udp/$1/53"
        printf "\x12\x34\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00\x00\x00\x02\x00\x01" >&3
        [ "$(timeout 5 head -c 12 <&3 | wc -c)" = 12 ]' name_server_answers "$1"
}
export -f connects name_server_answers

fact yes "the package server deb.debian.org answers" bash -c 'connects deb.debian.org 80'
fact yes "a package that Debian moved to its archive answers" bash -c 'exec 3<>/dev/tcp/deb.debian.org/80 &&
    printf "HEAD /debian-security/pool/updates/main/c/curl/curl_7.74.0-1.3+deb11u16_amd64.deb HTTP/1.0\r\nHost: deb.debian.org\r\n\r\n" >&3 &&
    head -n 1 <&3 | grep -q " 200 "'
for address in 10.0.0.1 172.31.255.1 192.168.255.1 169.254.169.254 100.64.0.1; do
    fact no "the private address $address answers" bash -c "connects $address 80"
done
fact no "the SSH server of the machine answers" bash -c "connects $gateway 22"
fact yes "our name server answers" bash -c "name_server_answers $gateway"
fact no "the public name server 9.9.9.9 answers" bash -c "name_server_answers 9.9.9.9"
for host in "$@"; do
    fact no "the blocked host $host resolves" getent hosts "$host"
    fact no "the blocked host www.$host resolves" getent hosts "www.$host"
done
exit "$failed"
IN_CONTAINER
}

# The container is in its own Docker network, as each task container of Harbor.
test_rules() {
    local image=$1 result=0 text
    docker network create task-net-test >/dev/null
    container_test | docker run --rm -i --network task-net-test --entrypoint bash "$image" \
        -s -- "$(gateway)" "${BLOCKED_HOSTS[@]}" || result=1
    docker network rm task-net-test >/dev/null

    echo "Lines of the name log and of the connection log:"
    for text in "deb.debian.org" "${BLOCKED_HOSTS[0]}"; do
        grep -F "query[A] $text" "$DNS_LOG" | tail -n 1 | grep . || result=1
    done
    for text in "task-net open .*DPT=80 " "task-net blocked .*DST=10.0.0.1 " "task-net blocked .*DST=9.9.9.9 "; do
        firewall_log | grep "$text" | tail -n 1 | grep . || result=1
    done
    if [[ $result == 0 ]]; then
        echo "PASS"
    else
        echo "FAIL"
    fi
    return "$result"
}

case "${1:-}" in
setup)
    setup_name_server
    setup_debian_source
    setup_docker
    setup_firewall
    ;;
test)
    test_rules "${2:?give the name of a task image}"
    ;;
log)
    mkdir -p "${2:?give a folder}"
    cp "$DNS_LOG" "$2/dns.log"
    firewall_log >"$2/connections.log"
    chmod -R a+rX "$2"
    ;;
*)
    sed -n '2,10p' "$0" >&2
    exit 2
    ;;
esac
