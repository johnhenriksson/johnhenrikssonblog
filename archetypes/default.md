---
title: '{{ replace .File.ContentBaseName "-" " " | title }}'
date: {{ now.Format "2006-01-02" }}
# 120-160 characters: what the reader will be able to do, incl. product names/versions. Required (build fails without it).
description: ''
# 2-4 tags from: netapp, ontap, trident, vmware, vsphere, vcloud-director, veeam, proxmox,
# kubernetes, prometheus, terraform, packer, ansible, powershell, security, networking,
# homelab, certification, community
tags: []
draft: true
---
