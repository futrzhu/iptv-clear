# iptv-clear

- **自动处理**：GitHub Actions 每 8 小时拉取上游直播源 → 提取分类 → 清洗去重 → 统一命名 → 按模板排序，结果自动提交到本仓库

## 订阅地址

每个地址独立成块，点右上角复制按钮即可。

电视源1

```
https://cdn.jsdelivr.net/gh/futrzhu/iptv-clear@main/live_cctv_ws.txt
```

```
https://cdn.jsdelivr.net/gh/futrzhu/iptv-clear@main/live_cctv_ws.m3u
```

电视源2

```
https://cdn.jsdelivr.net/gh/futrzhu/iptv-clear@main/live_ipv4_multicast.txt
```

```
https://cdn.jsdelivr.net/gh/futrzhu/iptv-clear@main/live_ipv4_multicast.m3u
```

## 频道模板

只保留以下 50 个频道，并按此顺序排列（同名频道的多条线路聚合在一起）：

**央视**：CCTV1、CCTV2、CCTV3、CCTV4、CCTV5、CCTV5+、CCTV6、CCTV7、CCTV8、CCTV9、CCTV10、CCTV11、CCTV12、CCTV13、CCTV14、CCTV15、CCTV16、CCTV17

**卫视（按此顺序）**：北京、天津、河北、山西、内蒙古、辽宁、吉林、黑龙江、东方（上海东方）、江苏、浙江、安徽、东南（福建东南）、江西、山东、河南、湖北、湖南、广东、深圳、广西、海南、重庆、四川、贵州、云南、西藏、陕西、甘肃、青海、宁夏、新疆

## 免责声明

本项目仅为个人学习用途的频道列表整理工具，不提供任何直播信号；所有频道链接均收集自互联网公开渠道，版权归原机构所有。请遵守所在地区法律法规，勿用于商业用途。
