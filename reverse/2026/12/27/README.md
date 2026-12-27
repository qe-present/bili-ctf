# ezcrackme by 7evendays

- 题目链接：https://crackmes.one/crackme/6b212a624ab951a9999daedc
- 题目 ID：6b212a624ab951a9999daedc
- 作者：7evendays
- 难度 / 质量：1.0 / 3.5
- 平台：Windows
- 上传日期：2026-12-15 11:54

## 解压后的目录结构

```text
├── crackme.zip
└── ezcrackme.exe
```

外层 crackmes.one 压缩包的解压密码是 `crackmes.one`，内层 ZIP 不需要密码。
# 
```
cmova   rcx, r13        ; Buf1
```
cmova 是一条条件传送指令，全称是 Conditional Move if Above，即“无符号大于时赋值”
CF = 0 且 ZF = 0