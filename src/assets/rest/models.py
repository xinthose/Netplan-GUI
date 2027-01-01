#!/usr/bin/python
# -*- coding: utf-8 -*-

from pydantic import BaseModel


class SubmitBridge(BaseModel):
    mac1: str
    mac2: str
    gateway: str
    addresses: list[str]
    nameservers: list[str]


class SubmitEth(BaseModel):
    mac: str
    dhcp: bool
    gateway: str
    addresses: list[str]
    nameservers: list[str]
    deleteEth: bool


class SubmitWiFi(BaseModel):
    gateway: str
    addresses: list[str]
    nameservers: list[str]
    deleteWiFi: bool
    ssid: str
    ssidPassword: str
    openNetwork: bool = False


class UpdateStationWifi(BaseModel):
    enabled: str  # 1/0
    network_name: str
    network_password: str
    enable_bridge: str  # 1/0
    network_ap_gateway: str
