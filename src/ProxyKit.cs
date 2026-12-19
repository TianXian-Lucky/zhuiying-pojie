using System;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Threading;
using System.Diagnostics;
using System.Collections.Generic;
using System.Net.NetworkInformation;
using System.Reflection;

namespace ProxyKit
{
    class Program
    {
        static TcpListener listener;
        static volatile bool stop = false;
        static int port = 8080;
        static string mode = "card";
        static byte[] blobCard;
        static byte[] blobNopopup;
        static byte[] blob;
        static string exeDir;
        static string adbPath;
        static bool noAdb = false;
        static bool lanMode = false;
        static bool keepProxy = false;
        static string overrideProxyIp = null;
        static string pkg = "com.example.lieying";
        static string launcher = "com.example.lieying/com.example.lieying.QkiEuFegCnrXCpoKBXG";

        static void Main(string[] args)
        {
            try { Console.OutputEncoding = new UTF8Encoding(false); } catch { }
            exeDir = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\');
            for (int i = 0; i < args.Length; i++)
            {
                string a = args[i];
                if (a == "--mode" && i + 1 < args.Length) mode = args[++i];
                else if (a == "--port" && i + 1 < args.Length) port = int.Parse(args[++i]);
                else if (a == "--no-adb") noAdb = true;
                else if (a == "--lan") lanMode = true;
                else if (a == "--keep-proxy") keepProxy = true;
                else if (a == "--proxy-ip" && i + 1 < args.Length) overrideProxyIp = args[++i];
            }
            blobCard = LoadRes("BlobCard", "blob_card.txt");
            blobNopopup = LoadRes("BlobNopopup", "blob_nopopup.txt");
            blob = (mode == "nopopup") ? blobNopopup : blobCard;
            if (blob == null || blob.Length == 0)
            {
                Console.WriteLine("错误：找不到配置数据 (tools\\blob_card.txt / blob_nopopup.txt)。");
                Environment.Exit(2);
            }

            Console.WriteLine("==================================================");
            Console.WriteLine(" 追影 卡密绕过助手 ProxyKit 1.0   模式: " + mode);
            Console.WriteLine("==================================================");
            try
            {
                listener = new TcpListener(IPAddress.Any, port);
                listener.Start();
            }
            catch (Exception ex)
            {
                Console.WriteLine("错误：端口 " + port + " 启动失败：" + ex.Message);
                Console.WriteLine("请关闭占用该端口的程序后重试。");
                Console.WriteLine("按任意键退出。");
                try { Console.ReadKey(true); } catch { }
                Environment.Exit(2);
            }
            Thread acceptThread = new Thread(AcceptLoop);
            acceptThread.IsBackground = true;
            acceptThread.Start();
            Console.WriteLine("本地代理已启动：0.0.0.0:" + port);

            Console.CancelKeyPress += delegate(object sender, ConsoleCancelEventArgs e)
            {
                e.Cancel = true;
                stop = true;
                Cleanup();
                Environment.Exit(0);
            };
            AppDomain.CurrentDomain.ProcessExit += delegate { Cleanup(); };

            if (noAdb)
            {
                Console.WriteLine("已禁用 ADB 流程 --no-adb；代理继续运行。按 Ctrl+C 退出。");
                while (!stop) Thread.Sleep(500);
                return;
            }

            adbPath = FindAdb();
            if (adbPath == null)
            {
                Console.WriteLine("错误：找不到 adb.exe（应在 " + exeDir + "\\adb\\adb.exe）。");
                Console.WriteLine("请重新获取完整文件夹。");
                WaitExit();
                return;
            }
            Console.WriteLine("ADB: " + adbPath);

            if (!WaitForDevice())
            {
                Cleanup();
                WaitExit();
                return;
            }

            // 1. 安装 APK（已安装则跳过）
            string apk = Path.Combine(exeDir, "追影.apk");
            string pm = Run("shell pm path " + pkg, false);
            if (pm.IndexOf("package:", StringComparison.Ordinal) < 0)
            {
                if (!File.Exists(apk))
                {
                    Console.WriteLine("错误：找不到 " + apk + "，请确认文件夹完整。");
                    WaitExit();
                    return;
                }
                Console.WriteLine("正在安装 追影.apk（首次安装约需 10-30 秒）...");
                string ins = Run("install -r \"" + apk + "\"", true);
                if (ins.IndexOf("Success", StringComparison.Ordinal) < 0)
                {
                    if (ins.IndexOf("UPDATE_INCOMPATIBLE", StringComparison.Ordinal) >= 0 ||
                        ins.IndexOf("signatures", StringComparison.OrdinalIgnoreCase) >= 0)
                    {
                        Console.WriteLine("检测到已安装版本签名不一致，先卸载旧版再安装...");
                        Run("uninstall " + pkg, true);
                        ins = Run("install -r \"" + apk + "\"", true);
                    }
                    if (ins.IndexOf("Success", StringComparison.Ordinal) < 0)
                    {
                        Console.WriteLine("安装失败，请确认手机已允许『通过 USB 安装应用』后重试。");
                        WaitExit();
                        return;
                    }
                }
            }
            else
            {
                Console.WriteLine("已检测到 追影 已安装，跳过安装。");
            }

            // 2. 设置代理
            string proxyAddr;
            if (lanMode)
            {
                string ip = overrideProxyIp;
                if (ip == null) ip = GetLanIp();
                if (ip == null)
                {
                    Console.WriteLine("错误：未检测到可用局域网 IP，请改用 USB 模式（不带 --lan）。");
                    WaitExit();
                    return;
                }
                proxyAddr = ip + ":" + port;
                Console.WriteLine("局域网模式：手机与电脑需在同一 Wi-Fi。");
            }
            else
            {
                Run("reverse tcp:" + port + " tcp:" + port, false);
                proxyAddr = "127.0.0.1:" + port;
            }
            Run("shell settings put global http_proxy " + proxyAddr, false);
            Console.WriteLine("手机全局代理已指向：" + proxyAddr);

            // 3. 注入配置缓存（恢复备份）
            string ab = Path.Combine(exeDir, "inject.ab");
            Console.WriteLine();
            Console.WriteLine(">>> 请在手机屏幕上点击『恢复我的数据』/『继续』确认恢复（超时前不会继续）。");
            Console.Out.Flush();
            string rst = Run("restore \"" + ab + "\"", true);
            Console.WriteLine("备份恢复流程结束。");
            Thread.Sleep(1200);

            // 4. 启动应用
            Run("shell am force-stop " + pkg, false);
            Run("shell am start -n " + launcher, false);
            Console.WriteLine();
            Console.WriteLine("已启动 追影。");
            Console.WriteLine("在手机卡密页输入任意 1-32 位字符串，点『验证卡密』即可进入主界面。");
            Console.WriteLine("使用期间请保持本窗口运行；" + (lanMode ? "并保持手机与电脑同一 Wi-Fi。" : "并保持数据线连接。"));
            Console.WriteLine("按 Ctrl+C 退出并自动清除手机代理（--keep-proxy 可保留代理设置）。");
            while (!stop) Thread.Sleep(500);
        }

        static void WaitExit()
        {
            Console.WriteLine("按任意键退出。");
            try { Console.ReadKey(true); } catch { }
        }

        static byte[] LoadRes(string name, string file)
        {
            try
            {
                using (Stream s = Assembly.GetExecutingAssembly().GetManifestResourceStream(name))
                {
                    if (s != null)
                    {
                        MemoryStream ms = new MemoryStream();
                        s.CopyTo(ms);
                        return ms.ToArray();
                    }
                }
            }
            catch { }
            string p = Path.Combine(exeDir, "tools", file);
            if (File.Exists(p)) return File.ReadAllBytes(p);
            return new byte[0];
        }

        static string FindAdb()
        {
            string p = Path.Combine(exeDir, "adb", "adb.exe");
            if (File.Exists(p)) return p;
            // 搜索 PATH
            string envPath = Environment.GetEnvironmentVariable("PATH");
            if (envPath != null)
            {
                foreach (string d in envPath.Split(';'))
                {
                    try
                    {
                        string q = Path.Combine(d.Trim(), "adb.exe");
                        if (File.Exists(q)) return q;
                    }
                    catch { }
                }
            }
            return null;
        }

        static string Run(string args, bool echo)
        {
            try
            {
                ProcessStartInfo psi = new ProcessStartInfo();
                psi.FileName = adbPath;
                psi.Arguments = args;
                psi.UseShellExecute = false;
                psi.RedirectStandardOutput = true;
                psi.RedirectStandardError = true;
                psi.CreateNoWindow = true;
                Process p = Process.Start(psi);
                string outp = p.StandardOutput.ReadToEnd();
                string err = p.StandardError.ReadToEnd();
                p.WaitForExit();
                string all = (outp + err).Trim();
                if (echo && all.Length > 0) Console.WriteLine(all);
                return outp + "\n" + err;
            }
            catch (Exception ex)
            {
                Console.WriteLine("执行 adb 失败：" + ex.Message);
                return "";
            }
        }

        static bool WaitForDevice()
        {
            Console.WriteLine("请用数据线连接手机，并在手机弹窗中允许 USB 调试。");
            bool printed = false;
            while (!stop)
            {
                string o = Run("devices", false);
                string[] lines = o.Replace("\r", "").Split('\n');
                bool ok = false;
                foreach (string l in lines)
                {
                    if (l.IndexOf("\tdevice", StringComparison.Ordinal) >= 0) ok = true;
                }
                if (ok)
                {
                    Console.WriteLine();
                    Console.WriteLine("设备已连接。");
                    return true;
                }
                if (!printed)
                {
                    Console.WriteLine("等待设备中...");
                    printed = true;
                }
                else
                {
                    Console.Write(".");
                    Console.Out.Flush();
                }
                Thread.Sleep(2000);
            }
            return false;
        }

        static string GetLanIp()
        {
            try
            {
                foreach (NetworkInterface ni in NetworkInterface.GetAllNetworkInterfaces())
                {
                    if (ni.OperationalStatus != OperationalStatus.Up) continue;
                    if (ni.NetworkInterfaceType == NetworkInterfaceType.Loopback ||
                        ni.NetworkInterfaceType == NetworkInterfaceType.Tunnel) continue;
                    string desc = (ni.Description + " " + ni.Name).ToLowerInvariant();
                    if (desc.IndexOf("hyper-v") >= 0 || desc.IndexOf("vethernet") >= 0 ||
                        desc.IndexOf("bluetooth") >= 0 || desc.IndexOf("虚拟") >= 0 ||
                        desc.IndexOf("loopback") >= 0) continue;
                    foreach (UnicastIPAddressInformation ua in ni.GetIPProperties().UnicastAddresses)
                    {
                        if (ua.Address.AddressFamily != AddressFamily.InterNetwork) continue;
                        string s = ua.Address.ToString();
                        if (s.StartsWith("127.") || s.StartsWith("169.254.")) continue;
                        return s;
                    }
                }
            }
            catch { }
            return null;
        }

        static void Cleanup()
        {
            try
            {
                if (keepProxy || noAdb || adbPath == null) return;
                Run("shell settings put global http_proxy :0", false);
                Run("reverse --remove tcp:" + port, false);
                Console.WriteLine("已清除手机代理设置。");
            }
            catch { }
        }

        static void AcceptLoop()
        {
            while (!stop)
            {
                try
                {
                    TcpClient c = listener.AcceptTcpClient();
                    Thread t = new Thread(delegate() { Handle(c); });
                    t.IsBackground = true;
                    t.Start();
                }
                catch { if (stop) break; Thread.Sleep(50); }
            }
        }

        static bool IsYunzhuru(string host)
        {
            string h = host.ToLowerInvariant();
            return h.IndexOf("yunzhuru.com") >= 0 || h.IndexOf("yunzhuru.cn") >= 0;
        }

        static void Handle(TcpClient client)
        {
            try
            {
                client.ReceiveTimeout = 30000;
                client.SendTimeout = 30000;
                NetworkStream ns = client.GetStream();
                byte[] raw = ReadReq(ns);
                if (raw == null) { client.Close(); return; }
                int hdrEnd = FindHdrEnd(raw);
                string head = Encoding.ASCII.GetString(raw, 0, hdrEnd);
                byte[] body = new byte[raw.Length - hdrEnd];
                Buffer.BlockCopy(raw, hdrEnd, body, 0, body.Length);
                string[] lines = head.Split(new string[] { "\r\n" }, StringSplitOptions.None);
                string[] rl = lines[0].Split(' ');
                if (rl.Length < 2) { client.Close(); return; }
                string method = rl[0];
                string target = rl[1];
                Dictionary<string, string> headers = new Dictionary<string, string>();
                List<string> headerLines = new List<string>();
                for (int i = 1; i < lines.Length; i++)
                {
                    int c = lines[i].IndexOf(':');
                    if (c > 0)
                    {
                        string k = lines[i].Substring(0, c).Trim().ToLowerInvariant();
                        string v = lines[i].Substring(c + 1).Trim();
                        headers[k] = v;
                        headerLines.Add(lines[i]);
                    }
                }

                if (method == "CONNECT")
                {
                    string host = target;
                    int p = 443;
                    int ci = target.LastIndexOf(':');
                    if (ci > 0)
                    {
                        host = target.Substring(0, ci);
                        try { p = int.Parse(target.Substring(ci + 1)); } catch { p = 443; }
                    }
                    if (IsYunzhuru(host))
                    {
                        Send(ns, "HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n", new byte[0]);
                        client.Close();
                        return;
                    }
                    Tunnel(client, ns, host, p);
                    return;
                }

                string host2;
                string path;
                if (target.StartsWith("http://", StringComparison.OrdinalIgnoreCase))
                {
                    string t = target.Substring(7);
                    int slash = t.IndexOf('/');
                    if (slash < 0) { host2 = t; path = "/"; }
                    else { host2 = t.Substring(0, slash); path = t.Substring(slash); }
                }
                else
                {
                    host2 = headers.ContainsKey("host") ? headers["host"] : "";
                    path = target;
                }
                string hostOnly = host2;
                int port2 = 80;
                int ci2 = host2.LastIndexOf(':');
                if (ci2 > 0 && host2.IndexOf(']', ci2) < 0)
                {
                    hostOnly = host2.Substring(0, ci2);
                    try { port2 = int.Parse(host2.Substring(ci2 + 1)); } catch { port2 = 80; }
                }

                if (path.IndexOf("/shell.php", StringComparison.OrdinalIgnoreCase) >= 0)
                {
                    Console.WriteLine("[" + DateTime.Now.ToString("HH:mm:ss") + "] 下发配置 -> " + host2 + " (" + blob.Length + " B)");
                    Send(ns, "HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: " + blob.Length + "\r\nConnection: close\r\n\r\n", blob);
                    client.Close();
                    return;
                }
                if (path.IndexOf("/kami/", StringComparison.OrdinalIgnoreCase) >= 0)
                {
                    byte[] ok = Encoding.ASCII.GetBytes("ok");
                    Send(ns, "HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: 2\r\nConnection: close\r\n\r\n", ok);
                    client.Close();
                    return;
                }
                if (IsYunzhuru(hostOnly))
                {
                    Send(ns, "HTTP/1.1 404 Not Found\r\nContent-Length: 2\r\nConnection: close\r\n\r\n{}", new byte[0]);
                    client.Close();
                    return;
                }

                // 转发普通 HTTP
                Forward(client, ns, method, path, headers, headerLines, body, hostOnly, port2);
            }
            catch { }
            finally { try { client.Close(); } catch { } }
        }

        static void Send(NetworkStream ns, string head, byte[] body)
        {
            byte[] hb = Encoding.ASCII.GetBytes(head);
            ns.Write(hb, 0, hb.Length);
            if (body != null && body.Length > 0) ns.Write(body, 0, body.Length);
            ns.Flush();
        }

        static int FindHdrEnd(byte[] b)
        {
            for (int i = 3; i < b.Length; i++)
            {
                if (b[i - 3] == 13 && b[i - 2] == 10 && b[i - 1] == 13 && b[i] == 10) return i + 1;
            }
            return -1;
        }

        static byte[] ReadReq(NetworkStream ns)
        {
            MemoryStream ms = new MemoryStream();
            byte[] tmp = new byte[8192];
            int hdrEnd = -1;
            int contentLen = 0;
            while (true)
            {
                int n = ns.Read(tmp, 0, tmp.Length);
                if (n <= 0) break;
                ms.Write(tmp, 0, n);
                byte[] cur = ms.ToArray();
                if (hdrEnd < 0)
                {
                    hdrEnd = FindHdrEnd(cur);
                    if (hdrEnd > 0)
                    {
                        string head = Encoding.ASCII.GetString(cur, 0, hdrEnd);
                        string[] ls = head.Split(new string[] { "\r\n" }, StringSplitOptions.None);
                        for (int i = 1; i < ls.Length; i++)
                        {
                            int c = ls[i].IndexOf(':');
                            if (c > 0 && ls[i].Substring(0, c).Trim().ToLowerInvariant() == "content-length")
                            {
                                try { contentLen = int.Parse(ls[i].Substring(c + 1).Trim()); } catch { contentLen = 0; }
                            }
                        }
                    }
                }
                if (hdrEnd > 0 && cur.Length >= hdrEnd + contentLen) break;
                if (cur.Length > 4 * 1024 * 1024) break;
            }
            if (ms.Length == 0) return null;
            return ms.ToArray();
        }

        static void Tunnel(TcpClient client, NetworkStream ns, string host, int port2)
        {
            TcpClient up = new TcpClient();
            try
            {
                IAsyncResult ar = up.BeginConnect(host, port2, null, null);
                if (!ar.AsyncWaitHandle.WaitOne(10000, false))
                {
                    Send(ns, "HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n", new byte[0]);
                    up.Close();
                    return;
                }
                up.EndConnect(ar);
                Send(ns, "HTTP/1.1 200 Connection Established\r\n\r\n", new byte[0]);
                NetworkStream uns = up.GetStream();
                Thread t = new Thread(delegate() { Pump(uns, ns); });
                t.IsBackground = true;
                t.Start();
                Pump(ns, uns);
                t.Join(30000);
            }
            catch
            {
                try { Send(ns, "HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n", new byte[0]); } catch { }
            }
            finally
            {
                try { up.Close(); } catch { }
                try { client.Close(); } catch { }
            }
        }

        static void Pump(NetworkStream src, NetworkStream dst)
        {
            try
            {
                byte[] buf = new byte[32768];
                while (true)
                {
                    int n = src.Read(buf, 0, buf.Length);
                    if (n <= 0) break;
                    dst.Write(buf, 0, n);
                    dst.Flush();
                }
            }
            catch { }
            try { dst.Close(); } catch { }
        }

        static void Forward(TcpClient client, NetworkStream ns, string method, string path,
            Dictionary<string, string> headers, List<string> headerLines, byte[] body, string host, int port2)
        {
            TcpClient up = new TcpClient();
            try
            {
                IAsyncResult ar = up.BeginConnect(host, port2, null, null);
                if (!ar.AsyncWaitHandle.WaitOne(10000, false))
                {
                    Send(ns, "HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n", new byte[0]);
                    client.Close();
                    return;
                }
                up.EndConnect(ar);
                NetworkStream uns = up.GetStream();
                StringBuilder sb = new StringBuilder();
                sb.Append(method).Append(' ').Append(path).Append(" HTTP/1.1\r\n");
                foreach (string l in headerLines)
                {
                    string lk = l.Substring(0, l.IndexOf(':')).Trim().ToLowerInvariant();
                    if (lk == "proxy-connection" || lk == "connection" || lk == "keep-alive" || lk == "proxy-authorization") continue;
                    sb.Append(l).Append("\r\n");
                }
                sb.Append("Connection: close\r\n\r\n");
                byte[] hb = Encoding.ASCII.GetBytes(sb.ToString());
                uns.Write(hb, 0, hb.Length);
                if (body != null && body.Length > 0) uns.Write(body, 0, body.Length);
                uns.Flush();
                byte[] buf = new byte[32768];
                while (true)
                {
                    int n = uns.Read(buf, 0, buf.Length);
                    if (n <= 0) break;
                    ns.Write(buf, 0, n);
                    ns.Flush();
                }
                up.Close();
            }
            catch
            {
                try { Send(ns, "HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n", new byte[0]); } catch { }
            }
            finally
            {
                try { up.Close(); } catch { }
                try { client.Close(); } catch { }
            }
        }
    }
}
