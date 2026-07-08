# Simulated IoT/edge device: a bare Linux host reachable over SSH, the same
# way Ansible would reach a real gateway/edge box in the field.
FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive

# There's no init system in this container (sshd is PID 1), so package
# postinst scripts must not try to start services via invoke-rc.d — that
# either fails or hangs waiting on a service manager that doesn't exist here.
# Ansible starts/reloads nginx directly instead, once it's installed.
RUN printf '#!/bin/sh\nexit 101\n' > /usr/sbin/policy-rc.d \
    && chmod +x /usr/sbin/policy-rc.d

RUN apt-get update && apt-get install -y --no-install-recommends \
        openssh-server \
        python3 \
        python3-apt \
        sudo \
        curl \
        procps \
        iproute2 \
        lsb-release \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /var/run/sshd

RUN useradd -m -s /bin/bash ansible \
    && echo "ansible ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/ansible \
    && chmod 440 /etc/sudoers.d/ansible \
    && mkdir -p /home/ansible/.ssh \
    && chmod 700 /home/ansible/.ssh

COPY ansible/keys/id_rsa.pub /home/ansible/.ssh/authorized_keys
RUN chown -R ansible:ansible /home/ansible/.ssh \
    && chmod 600 /home/ansible/.ssh/authorized_keys

# Disable password auth entirely; key-based access only.
RUN sed -i \
      -e 's/#PasswordAuthentication yes/PasswordAuthentication no/' \
      -e 's/#PermitRootLogin prohibit-password/PermitRootLogin no/' \
      /etc/ssh/sshd_config

EXPOSE 22
CMD ["/usr/sbin/sshd", "-D", "-e"]
