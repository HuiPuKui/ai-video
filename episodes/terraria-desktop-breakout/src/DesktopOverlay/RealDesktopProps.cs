using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Drawing.Text;
using System.Runtime.InteropServices;
using System.Text.Json;
using Raylib_cs;

namespace DesktopOverlay;

public class RealFileSlot
{
    public string FileName { get; set; } = "";
    public string DesktopPath { get; set; } = "";
    public string StagingPath { get; set; } = "";
    public bool CreatedByUs { get; set; }
    public bool IsTrashTarget { get; set; }
    public int Damage { get; set; }
    public int ScreenX { get; set; }
    public int ScreenY { get; set; }
    public bool HiddenOnDesktop { get; set; }
    public bool SentToRecycleBin { get; set; }
}

public class CalibrationConfig
{
    public List<RealFileSlot> Files { get; set; } = new();
    public int RecycleBinX { get; set; }
    public int RecycleBinY { get; set; }
    public bool Calibrated { get; set; }
}

public class RealDesktopProps : IDisposable
{
    public const int FileCount = 3;
    public static readonly string[] DefaultNames =
    {
        "高数作业.txt",
        "神秘压缩包.zip",
        "毕业论文_最终版_改12.txt"
    };

    private readonly string _desktopDir;
    private readonly string _stagingDir;
    private readonly string _configPath;
    private readonly string _sharedAssetDir;

    public CalibrationConfig Config { get; private set; } = new();
    public Texture2D[] FileTextures { get; } = new Texture2D[FileCount];
    public bool[] FileTextureLoaded { get; } = new bool[FileCount];
    public Texture2D CloseBtnTexture { get; private set; }
    public bool CloseBtnTexLoaded { get; private set; }
    public Raylib_cs.Color TitleBarPatchColor { get; private set; } = new(243, 243, 243, 255);

    private IntPtr _openedNotepadHwnd = IntPtr.Zero;
    public IntPtr OpenedNotepadHwnd => _openedNotepadHwnd;
    public void ClearOpenedNotepadHwnd() => _openedNotepadHwnd = IntPtr.Zero;
    private string _tauntDesktopPath = "";
    private bool _createdTauntFile;
    private CancellationTokenSource? _notepadCts;

    private IntPtr _quickNpHwnd = IntPtr.Zero;
    private string _quickNpPath = "";
    private bool _createdQuickNpFile;
    private CancellationTokenSource? _quickNpCts;

    public RealDesktopProps(string sharedAssetDir)
    {
        _sharedAssetDir = sharedAssetDir;
        _desktopDir = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
        _stagingDir = Path.Combine(sharedAssetDir, "staged_files");
        _configPath = Path.Combine(AppContext.BaseDirectory, "real_files.json");
        Directory.CreateDirectory(_stagingDir);
        LoadConfig();
        // Auto-recover any files left in staging if previous session crashed or was force-closed!
        RestoreAllHiddenFiles();
    }

    public void LoadConfig()
    {
        try
        {
            if (File.Exists(_configPath))
            {
                var loaded = JsonSerializer.Deserialize<CalibrationConfig>(File.ReadAllText(_configPath));
                if (loaded != null && loaded.Files.Count == FileCount)
                {
                    Config = loaded;
                    // Migrate slot filenames cleanly if DefaultNames changed (e.g. .docx -> .txt), preserving calibrated coordinates!
                    bool migrated = false;
                    for (int i = 0; i < FileCount; i++)
                    {
                        var slot = Config.Files[i];
                        if (!string.Equals(slot.FileName, DefaultNames[i], StringComparison.OrdinalIgnoreCase))
                        {
                            slot.FileName = DefaultNames[i];
                            slot.DesktopPath = Path.Combine(_desktopDir, DefaultNames[i]);
                            slot.StagingPath = Path.Combine(_stagingDir, DefaultNames[i]);
                            slot.HiddenOnDesktop = false;
                            slot.SentToRecycleBin = false;
                            slot.IsTrashTarget = false;
                            slot.Damage = i == 0 ? 88 : (i == 1 ? 120 : 160);
                            migrated = true;
                        }
                    }
                    if (migrated) SaveConfig();
                    EnsureTexturesBuilt();
                    Console.WriteLine($"[OK] Loaded real_files.json (Calibrated={Config.Calibrated})");
                    return;
                }
            }
        }
        catch { }

        InitDefaultSlots();
    }

    private void InitDefaultSlots()
    {
        Config = new CalibrationConfig
        {
            Calibrated = false,
            RecycleBinX = 1600,
            RecycleBinY = 620,
            Files = new List<RealFileSlot>
            {
                new() { FileName = DefaultNames[0], DesktopPath = Path.Combine(_desktopDir, DefaultNames[0]), StagingPath = Path.Combine(_stagingDir, DefaultNames[0]), Damage = 88, ScreenX = 1580, ScreenY = 180 },
                new() { FileName = DefaultNames[1], DesktopPath = Path.Combine(_desktopDir, DefaultNames[1]), StagingPath = Path.Combine(_stagingDir, DefaultNames[1]), Damage = 120, ScreenX = 1580, ScreenY = 300 },
                new() { FileName = DefaultNames[2], DesktopPath = Path.Combine(_desktopDir, DefaultNames[2]), StagingPath = Path.Combine(_stagingDir, DefaultNames[2]), IsTrashTarget = false, Damage = 160, ScreenX = 1580, ScreenY = 430 }
            }
        };
    }

    public void SaveConfig()
    {
        try
        {
            var opts = new JsonSerializerOptions { WriteIndented = true };
            File.WriteAllText(_configPath, JsonSerializer.Serialize(Config, opts));
        }
        catch { }
    }

    public void CreateHarmlessDummyFiles()
    {
        string[] contents =
        {
            "高等数学作业（测试占位文件）\r\n1. 求极限 lim(x->0) sin(x)/x = ?\r\n",
            "DUMMY_ZIP_PROP_FOR_TERRARIA_VIDEO",
            "毕业论文（最终版_改12）测试占位文件，仅用于视频拍摄，可随时删除。"
        };

        for (int i = 0; i < FileCount; i++)
        {
            var slot = Config.Files[i];
            slot.DesktopPath = Path.Combine(_desktopDir, slot.FileName);
            slot.StagingPath = Path.Combine(_stagingDir, slot.FileName);

            // Clean any leftover staged copy from previous take first
            if (File.Exists(slot.StagingPath) && !File.Exists(slot.DesktopPath))
            {
                try { File.Move(slot.StagingPath, slot.DesktopPath); } catch { }
            }

            if (!File.Exists(slot.DesktopPath))
            {
                File.WriteAllText(slot.DesktopPath, contents[i]);
                slot.CreatedByUs = true;
                Win32.SHChangeNotify(Win32.SHCNE_CREATE, Win32.SHCNF_PATHW | Win32.SHCNF_FLUSH, slot.DesktopPath, IntPtr.Zero);
            }
            slot.HiddenOnDesktop = false;
            slot.SentToRecycleBin = false;
        }

        Win32.SHChangeNotify(Win32.SHCNE_UPDATEDIR, Win32.SHCNF_PATHW | Win32.SHCNF_FLUSH, _desktopDir, IntPtr.Zero);
        SaveConfig();
        EnsureTexturesBuilt(forceRebuild: true);
        Console.WriteLine("[Num + / Num 8 / F9] Created/verified 3 harmless dummy files on your Desktop!");
        Console.WriteLine("     Drag them next to Terraria, then press [Num 9 / F10] 4 times to calibrate (3 files, no Recycle Bin!).");
    }

    public void EnsureTexturesBuilt(bool forceRebuild = false)
    {
        for (int i = 0; i < FileCount; i++)
        {
            if (FileTextureLoaded[i] && !forceRebuild) continue;

            var slot = Config.Files[i];
            string pngPath = Path.Combine(_sharedAssetDir, $"real_shell_file_{i}.png");
            string samplePath = File.Exists(slot.DesktopPath) ? slot.DesktopPath : (File.Exists(slot.StagingPath) ? slot.StagingPath : "");

            try
            {
                BuildShellIconWithLabelPng(samplePath, slot.FileName, pngPath);
                if (FileTextureLoaded[i])
                    Raylib.UnloadTexture(FileTextures[i]);

                FileTextures[i] = Raylib.LoadTexture(pngPath);
                FileTextureLoaded[i] = FileTextures[i].Id != 0;
            }
            catch (Exception ex)
            {
                Console.WriteLine($"[WARN] Could not build shell icon {i}: {ex.Message}");
            }
        }
    }

    private static void BuildShellIconWithLabelPng(string existingPath, string displayName, string outPng)
    {
        const int width = 152;
        const int height = 104;
        using var bmp = new Bitmap(width, height, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
        using var g = Graphics.FromImage(bmp);
        g.Clear(System.Drawing.Color.Transparent);
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.InterpolationMode = InterpolationMode.HighQualityBicubic;
        g.TextRenderingHint = TextRenderingHint.AntiAliasGridFit;

        // Extract REAL Windows Shell transparent icon for this exact file extension (.txt / .zip / .docx)
        bool drewIcon = false;
        if (!string.IsNullOrEmpty(existingPath) && File.Exists(existingPath))
        {
            if (Win32.SHGetFileInfo(existingPath, 0, out SHFILEINFO shfi, (uint)Marshal.SizeOf<SHFILEINFO>(), Win32.SHGFI_ICON | Win32.SHGFI_LARGEICON) != IntPtr.Zero && shfi.hIcon != IntPtr.Zero)
            {
                try
                {
                    using var icon = (Icon)Icon.FromHandle(shfi.hIcon).Clone();
                    g.DrawIcon(icon, new System.Drawing.Rectangle((width - 52) / 2, 4, 52, 52));
                    drewIcon = true;
                }
                finally
                {
                    Win32.DestroyIcon(shfi.hIcon);
                }
            }
        }

        if (!drewIcon)
        {
            // Minimal fallback white document outline if file temporarily missing before F9
            using var brush = new SolidBrush(System.Drawing.Color.FromArgb(245, 245, 250));
            using var pen = new Pen(System.Drawing.Color.FromArgb(140, 150, 170), 2);
            g.FillRectangle(brush, (width - 40) / 2, 8, 40, 48);
            g.DrawRectangle(pen, (width - 40) / 2, 8, 40, 48);
        }

        // Render REAL Windows desktop label font ("Microsoft YaHei UI") with crisp dark drop shadow
        string shortLabel = displayName.Length > 10 ? displayName[..10] + "\n" + displayName[10..] : displayName;
        using var font = new System.Drawing.Font("Microsoft YaHei UI", 11f, FontStyle.Bold, GraphicsUnit.Point);
        using var sf = new StringFormat { Alignment = StringAlignment.Center, LineAlignment = StringAlignment.Near };
        var textRect = new RectangleF(2, 60, width - 4, 42);
        var shadowRect = new RectangleF(3, 61, width - 4, 42);
        using var shadowBrush = new SolidBrush(System.Drawing.Color.FromArgb(215, 0, 0, 0));
        using var textBrush = new SolidBrush(System.Drawing.Color.White);

        g.DrawString(shortLabel, font, shadowBrush, shadowRect, sf);
        g.DrawString(shortLabel, font, textBrush, textRect, sf);

        bmp.Save(outPng, System.Drawing.Imaging.ImageFormat.Png);
    }

    public bool GrabRealFileFromDesktop(int idx)
    {
        if (idx < 0 || idx >= FileCount) return false;
        var slot = Config.Files[idx];
        EnsureTexturesBuilt();

        // Hide the REAL desktop file via File.Move (zero Explorer injection, zero AV flags!)
        try
        {
            if (File.Exists(slot.DesktopPath))
            {
                if (File.Exists(slot.StagingPath)) File.Delete(slot.StagingPath);
                File.Move(slot.DesktopPath, slot.StagingPath);
                slot.HiddenOnDesktop = true;
                Win32.SHChangeNotify(Win32.SHCNE_DELETE, Win32.SHCNF_PATHW | Win32.SHCNF_FLUSH, slot.DesktopPath, IntPtr.Zero);
                Win32.SHChangeNotify(Win32.SHCNE_UPDATEDIR, Win32.SHCNF_PATHW | Win32.SHCNF_FLUSH, _desktopDir, IntPtr.Zero);
                Console.WriteLine($"[REAL FILE] Grabbed '{slot.FileName}' -> real desktop icon removed!");
                return true;
            }
        }
        catch (Exception ex)
        {
            Console.WriteLine($"[WARN] File.Move failed for '{slot.FileName}': {ex.Message}");
        }
        return false;
    }

    public bool SendStagedFileToRealRecycleBin(int idx)
    {
        if (idx < 0 || idx >= FileCount) return false;
        var slot = Config.Files[idx];

        // Safety gate: NEVER delete any file we did not create ourselves!
        if (!slot.CreatedByUs)
        {
            Console.WriteLine($"[SAFETY] Refused to delete '{slot.FileName}' (not created by F9).");
            return false;
        }

        try
        {
            // Temporarily return from staging to desktopPath so Recycle Bin records "Original Location: Desktop"!
            if (File.Exists(slot.StagingPath) && !File.Exists(slot.DesktopPath))
                File.Move(slot.StagingPath, slot.DesktopPath);

            if (File.Exists(slot.DesktopPath))
            {
                bool ok = Win32.SendToRecycleBin(slot.DesktopPath);
                if (ok)
                {
                    slot.HiddenOnDesktop = false;
                    slot.SentToRecycleBin = true;
                    Console.WriteLine($"[REAL RECYCLE BIN] '{slot.FileName}' genuinely moved to Windows Recycle Bin!");
                }
                return ok;
            }
        }
        catch (Exception ex)
        {
            Console.WriteLine($"[WARN] Recycle Bin move failed: {ex.Message}");
        }
        return false;
    }

    public void CaptureRealCloseButton(RECT winR)
    {
        try
        {
            // Standard Win11 window close button sits at top-right: width ~46px, height ~30px
            int bx = winR.Right - 53;
            int by = winR.Top + 1;
            const int bw = 46;
            const int bh = 30;

            using var bmp = new Bitmap(bw, bh, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
            using var g = Graphics.FromImage(bmp);
            g.CopyFromScreen(bx, by, 0, 0, new Size(bw, bh), CopyPixelOperation.SourceCopy);

            // Sample solid title-bar background left of minimize button
            RefreshTitleBarPatchColor(winR);

            // Draw subtle glowing red crack border onto ripped X sprite so it pops on camera!
            using (var pen = new Pen(System.Drawing.Color.FromArgb(255, 255, 65, 65), 3f))
                g.DrawRectangle(pen, 1, 1, bw - 3, bh - 3);

            string outPath = Path.Combine(_sharedAssetDir, "ripped_close_btn.png");
            bmp.Save(outPath, System.Drawing.Imaging.ImageFormat.Png);

            if (CloseBtnTexLoaded) Raylib.UnloadTexture(CloseBtnTexture);
            CloseBtnTexture = Raylib.LoadTexture(outPath);
            CloseBtnTexLoaded = CloseBtnTexture.Id != 0;
        }
        catch (Exception ex)
        {
            Console.WriteLine($"[WARN] CaptureRealCloseButton: {ex.Message}");
        }
    }

    public void CreateTauntFileAndOpenNotepad(RECT monitorR, int avoidRightScreenX, Action playTickSound)
    {
        CancelTauntSequence();
        // Close any previous taunt Notepad window cleanly so a fresh huge window pops out every time!
        if (_openedNotepadHwnd != IntPtr.Zero && Win32.IsWindow(_openedNotepadHwnd))
        {
            Win32.PostMessage(_openedNotepadHwnd, Win32.WM_CLOSE, IntPtr.Zero, IntPtr.Zero);
            _openedNotepadHwnd = IntPtr.Zero;
        }

        _notepadCts = new CancellationTokenSource();
        var token = _notepadCts.Token;

        // Create a brand-new real file right on the user's Desktop named "菜就多练.txt"
        _tauntDesktopPath = Path.Combine(_desktopDir, "菜就多练.txt");
        if (!File.Exists(_tauntDesktopPath))
        {
            _createdTauntFile = true;
        }
        try
        {
            File.WriteAllText(_tauntDesktopPath, "");
            Win32.SHChangeNotify(Win32.SHCNE_CREATE, Win32.SHCNF_PATHW | Win32.SHCNF_FLUSH, _tauntDesktopPath, IntPtr.Zero);
            Win32.SHChangeNotify(Win32.SHCNE_UPDATEDIR, Win32.SHCNF_PATHW | Win32.SHCNF_FLUSH, _desktopDir, IntPtr.Zero);
            Console.WriteLine($"[TAUNT] Created real Desktop file: {_tauntDesktopPath}");
        }
        catch (Exception ex)
        {
            Console.WriteLine($"[WARN] Could not create 菜就多练.txt: {ex.Message}");
            return;
        }

        string tauntPath = _tauntDesktopPath;
        Task.Run(async () =>
        {
            try
            {
                var beforeNotepad = Win32.SnapshotWindowsByClass("Notepad");
                Process.Start(new ProcessStartInfo("notepad.exe", $"\"{tauntPath}\"") { UseShellExecute = true });

                // Wait for a brand-new Notepad HWND first (~1.0s).
                // On Win11 tabbed Notepad, opening a file may reuse an existing window instead of spawning a new HWND!
                IntPtr npHwnd = IntPtr.Zero;
                for (int i = 0; i < 25 && !token.IsCancellationRequested; i++)
                {
                    await Task.Delay(120, token);
                    npHwnd = Win32.FindWindowByClassAndTitleContains("Notepad", "", beforeNotepad);
                    if (npHwnd != IntPtr.Zero) break;

                    if (i >= 7)
                    {
                        npHwnd = Win32.FindWindowByClassAndTitleContains("Notepad", "菜就多练");
                        if (npHwnd != IntPtr.Zero) break;
                    }
                    if (i >= 14)
                    {
                        npHwnd = Win32.FindWindowByClassAndTitleContains("Notepad", "");
                        if (npHwnd != IntPtr.Zero) break;
                    }
                }

                if (npHwnd == IntPtr.Zero)
                {
                    Console.WriteLine("[WARN] Could not locate Notepad window!");
                    return;
                }

                _openedNotepadHwnd = npHwnd;
                int monW = Math.Max(800, monitorR.Width);
                int monH = Math.Max(600, monitorR.Height);
                int npW = Math.Min(860, Math.Max(600, monW - 520));
                int npH = Math.Min(380, Math.Max(300, monH - 260));
                // Strictly dock RIGHT of Skeletron so Notepad NEVER overlaps his skull/arms or causes false collision!
                int minSafeX = Math.Clamp(avoidRightScreenX + 60, monitorR.Left + 420, monitorR.Right - 420);
                int availW = monitorR.Right - minSafeX - 28;
                if (availW >= 460 && npW > availW) npW = availW;
                int npX = Math.Max(minSafeX, monitorR.Right - npW - 36);
                int npY = monitorR.Top + 56;

                Win32.ShowWindow(npHwnd, Win32.SW_RESTORE);
                Win32.SetWindowPos(npHwnd, Win32.HWND_TOPMOST, npX, npY, npW, npH, Win32.SWP_SHOWWINDOW);
                bool fgOk = Win32.ForceForegroundWindow(npHwnd);
                Console.WriteLine($"[TAUNT] Notepad HWND=0x{npHwnd.ToInt64():X} rect=({npX},{npY},{npW}x{npH}) fg={fgOk}");
                await Task.Delay(500, token);

                // Locate Win11 RichEditD2DPT (or classic Edit) child control
                // NOTE: Never send EM_GETZOOM cross-process (it takes raw pointers and crashes Notepad.exe!).
                // EM_SETZOOM passes pure integer values (5 / 1 = 500%) and is 100% safe cross-process.
                IntPtr editHwnd = Win32.FindChildWindowByClasses(npHwnd, "RichEditD2DPT", "Edit");
                bool zoomed = false;
                if (editHwnd != IntPtr.Zero)
                {
                    IntPtr zRes = Win32.SendMessage(editHwnd, Win32.EM_SETZOOM, new IntPtr(5), new IntPtr(1));
                    zoomed = zRes != IntPtr.Zero;
                    Console.WriteLine($"[TAUNT] Edit child=0x{editHwnd.ToInt64():X} EM_SETZOOM(5/1)={zRes}");
                }

                // Fallback: hold Ctrl and press '=' 35x to crank Win11 Notepad zoom up toward ~500%!
                if (!zoomed)
                {
                    Win32.ForceForegroundWindow(npHwnd);
                    await Task.Delay(120, token);
                    try
                    {
                        Win32.SendKeyDown(Win32.VK_CONTROL);
                        await Task.Delay(30, token);
                        for (int z = 0; z < 35 && !token.IsCancellationRequested; z++)
                        {
                            Win32.SendKeyDown(Win32.VK_OEM_PLUS);
                            await Task.Delay(12, token);
                            Win32.SendKeyUp(Win32.VK_OEM_PLUS);
                            await Task.Delay(12, token);
                        }
                    }
                    finally
                    {
                        Win32.SendKeyUp(Win32.VK_CONTROL);
                    }
                    Console.WriteLine("[TAUNT] Applied Ctrl+= x35 zoom fallback");
                }
                await Task.Delay(140, token);

                string taunt = "菜 就 多 练 :)";
                foreach (char ch in taunt)
                {
                    if (token.IsCancellationRequested) break;
                    if (Win32.GetForegroundWindow() != npHwnd)
                        Win32.ForceForegroundWindow(npHwnd);
                    Win32.SendUnicodeChar(ch);
                    if (ch != ' ') playTickSound();
                    await Task.Delay(ch == ' ' ? 70 : 130, token);
                }
                Console.WriteLine($"[TAUNT] Finished typing (fg={Win32.GetForegroundWindow() == npHwnd})");

                // Save cleanly via Ctrl+S when Notepad is focused (avoids disk-change reload prompt!)
                if (!token.IsCancellationRequested && Win32.GetForegroundWindow() == npHwnd)
                {
                    await Task.Delay(100, token);
                    Win32.SendKeyCombo(Win32.VK_CONTROL, Win32.VK_S);
                }
            }
            catch (OperationCanceledException) { }
            catch (Exception ex)
            {
                Console.WriteLine($"[WARN] Notepad taunt error: {ex.Message}");
            }
        }, token);
    }

    public void CancelTauntSequence()
    {
        try { _notepadCts?.Cancel(); } catch { }
        _notepadCts?.Dispose();
        _notepadCts = null;
    }

    public void RefreshTitleBarPatchColor(RECT winR)
    {
        try
        {
            using var sampleBmp = new Bitmap(1, 1);
            using (var gs = Graphics.FromImage(sampleBmp))
            {
                gs.CopyFromScreen(winR.Right - 180, winR.Top + 12, 0, 0, new Size(1, 1), CopyPixelOperation.SourceCopy);
            }
            var sc = sampleBmp.GetPixel(0, 0);
            TitleBarPatchColor = new Raylib_cs.Color(sc.R, sc.G, sc.B, (byte)255);
        }
        catch { }
    }

    public void ShowQuickRealNotepadTaunt(RECT monitorR, RECT gameWinR, IntPtr returnFocusHwnd, string fileName, string text, Action playTickSound, int holdMs = 1000, Action? onPositioned = null)
    {
        CloseQuickRealNotepad();
        _quickNpCts = new CancellationTokenSource();
        var token = _quickNpCts.Token;

        _quickNpPath = Path.Combine(_desktopDir, fileName);
        if (!File.Exists(_quickNpPath)) _createdQuickNpFile = true;
        try
        {
            // Create empty real file first — identical live-typing flow as 菜就多练.txt!
            File.WriteAllText(_quickNpPath, "");
            Win32.SHChangeNotify(Win32.SHCNE_CREATE, Win32.SHCNF_PATHW | Win32.SHCNF_FLUSH, _quickNpPath, IntPtr.Zero);
            Win32.SHChangeNotify(Win32.SHCNE_UPDATEDIR, Win32.SHCNF_PATHW | Win32.SHCNF_FLUSH, _desktopDir, IntPtr.Zero);
            Console.WriteLine($"[QUICK TAUNT] Created real Desktop file: {_quickNpPath}");
        }
        catch (Exception ex)
        {
            Console.WriteLine($"[WARN] Could not create {fileName}: {ex.Message}");
            return;
        }

        string path = _quickNpPath;
        Task.Run(async () =>
        {
            try
            {
                var beforeNotepad = Win32.SnapshotWindowsByClass("Notepad");
                Process.Start(new ProcessStartInfo("notepad.exe", $"\"{path}\"") { UseShellExecute = true });

                IntPtr npHwnd = IntPtr.Zero;
                for (int i = 0; i < 25 && !token.IsCancellationRequested; i++)
                {
                    await Task.Delay(110, token);
                    npHwnd = Win32.FindWindowByClassAndTitleContains("Notepad", "", beforeNotepad);
                    if (npHwnd != IntPtr.Zero) break;
                    if (i >= 7)
                    {
                        npHwnd = Win32.FindWindowByClassAndTitleContains("Notepad", Path.GetFileNameWithoutExtension(fileName));
                        if (npHwnd != IntPtr.Zero) break;
                    }
                    if (i >= 14)
                    {
                        npHwnd = Win32.FindWindowByClassAndTitleContains("Notepad", "");
                        if (npHwnd != IntPtr.Zero) break;
                    }
                }

                if (npHwnd == IntPtr.Zero)
                {
                    Console.WriteLine("[WARN] Quick real Notepad HWND not found!");
                    return;
                }

                _quickNpHwnd = npHwnd;
                int npW = Math.Min(680, Math.Max(500, monitorR.Width / 3));
                int npH = 280;
                int npX = gameWinR.Right + 16;
                if (npX + npW > monitorR.Right - 14)
                    npX = monitorR.Right - npW - 14;
                int npY = Math.Clamp(gameWinR.Top + 60, monitorR.Top + 52, monitorR.Bottom - npH - 64);

                Win32.ShowWindow(npHwnd, Win32.SW_RESTORE);
                Win32.SetWindowPos(npHwnd, Win32.HWND_TOPMOST, npX, npY, npW, npH, Win32.SWP_SHOWWINDOW);
                bool fgOk = Win32.ForceForegroundWindow(npHwnd);
                onPositioned?.Invoke();
                Console.WriteLine($"[QUICK TAUNT] Notepad HWND=0x{npHwnd.ToInt64():X} rect=({npX},{npY},{npW}x{npH}) fg={fgOk}");
                await Task.Delay(450, token);

                // Pure integer EM_SETZOOM(5, 1) (500%, 100% safe cross-process — NEVER EM_GETZOOM!)
                IntPtr editHwnd = Win32.FindChildWindowByClasses(npHwnd, "RichEditD2DPT", "Edit");
                bool zoomed = false;
                if (editHwnd != IntPtr.Zero)
                {
                    IntPtr zRes = Win32.SendMessage(editHwnd, Win32.EM_SETZOOM, new IntPtr(5), new IntPtr(1));
                    zoomed = zRes != IntPtr.Zero;
                    Console.WriteLine($"[QUICK TAUNT] Edit child=0x{editHwnd.ToInt64():X} EM_SETZOOM(5/1)={zRes}");
                }
                if (!zoomed)
                {
                    Win32.ForceForegroundWindow(npHwnd);
                    await Task.Delay(100, token);
                    try
                    {
                        Win32.SendKeyDown(Win32.VK_CONTROL);
                        await Task.Delay(25, token);
                        for (int z = 0; z < 35 && !token.IsCancellationRequested; z++)
                        {
                            Win32.SendKeyDown(Win32.VK_OEM_PLUS);
                            await Task.Delay(10, token);
                            Win32.SendKeyUp(Win32.VK_OEM_PLUS);
                            await Task.Delay(10, token);
                        }
                    }
                    finally
                    {
                        Win32.SendKeyUp(Win32.VK_CONTROL);
                    }
                }
                await Task.Delay(120, token);

                // Live character-by-character typing (identical to 菜就多练.txt!)
                foreach (char ch in text)
                {
                    if (token.IsCancellationRequested) break;
                    if (Win32.GetForegroundWindow() != npHwnd)
                        Win32.ForceForegroundWindow(npHwnd);
                    Win32.SendUnicodeChar(ch);
                    if (ch != ' ') playTickSound();
                    await Task.Delay(ch == ' ' ? 65 : 120, token);
                }

                // Save cleanly so closing triggers ZERO Save prompt!
                if (!token.IsCancellationRequested && Win32.GetForegroundWindow() == npHwnd)
                {
                    await Task.Delay(80, token);
                    Win32.SendKeyCombo(Win32.VK_CONTROL, Win32.VK_S);
                }

                // Hold 1.0s exact, then auto-close & return focus back to Terraria!
                await Task.Delay(Math.Max(500, holdMs), token);
            }
            catch (OperationCanceledException) { }
            catch (Exception ex)
            {
                Console.WriteLine($"[WARN] Quick real Notepad error: {ex.Message}");
            }
            finally
            {
                CloseQuickRealNotepadWindowOnly();
                CleanupQuickNpFile();
                if (returnFocusHwnd != IntPtr.Zero && Win32.IsWindow(returnFocusHwnd))
                    Win32.ForceForegroundWindow(returnFocusHwnd);
            }
        }, token);
    }

    public void CloseQuickRealNotepad()
    {
        try { _quickNpCts?.Cancel(); } catch { }
        _quickNpCts?.Dispose();
        _quickNpCts = null;
        CloseQuickRealNotepadWindowOnly();
        CleanupQuickNpFile();
    }

    private void CloseQuickRealNotepadWindowOnly()
    {
        if (_quickNpHwnd != IntPtr.Zero && Win32.IsWindow(_quickNpHwnd))
        {
            Win32.PostMessage(_quickNpHwnd, Win32.WM_CLOSE, IntPtr.Zero, IntPtr.Zero);
            _quickNpHwnd = IntPtr.Zero;
        }
    }

    private void CleanupQuickNpFile()
    {
        if (_createdQuickNpFile && !string.IsNullOrEmpty(_quickNpPath) && File.Exists(_quickNpPath))
        {
            try
            {
                File.Delete(_quickNpPath);
                Win32.SHChangeNotify(Win32.SHCNE_DELETE, Win32.SHCNF_PATHW | Win32.SHCNF_FLUSH, _quickNpPath, IntPtr.Zero);
            }
            catch { }
            _createdQuickNpFile = false;
        }
    }

    public void CloseTauntWindowAndCleanup()
    {
        CancelTauntSequence();
        CloseQuickRealNotepad();
        if (_openedNotepadHwnd != IntPtr.Zero && Win32.IsWindow(_openedNotepadHwnd))
        {
            Win32.PostMessage(_openedNotepadHwnd, Win32.WM_CLOSE, IntPtr.Zero, IntPtr.Zero);
            _openedNotepadHwnd = IntPtr.Zero;
        }
        if (_createdTauntFile && !string.IsNullOrEmpty(_tauntDesktopPath) && File.Exists(_tauntDesktopPath))
        {
            try
            {
                File.Delete(_tauntDesktopPath);
                Win32.SHChangeNotify(Win32.SHCNE_DELETE, Win32.SHCNF_PATHW | Win32.SHCNF_FLUSH, _tauntDesktopPath, IntPtr.Zero);
            }
            catch { }
            _createdTauntFile = false;
        }
    }

    public void RestoreAllHiddenFiles()
    {
        CancelTauntSequence();
        for (int i = 0; i < FileCount; i++)
        {
            var slot = Config.Files[i];
            try
            {
                if (File.Exists(slot.StagingPath) && !File.Exists(slot.DesktopPath))
                {
                    File.Move(slot.StagingPath, slot.DesktopPath);
                    slot.HiddenOnDesktop = false;
                    Win32.SHChangeNotify(Win32.SHCNE_CREATE, Win32.SHCNF_PATHW | Win32.SHCNF_FLUSH, slot.DesktopPath, IntPtr.Zero);
                    Console.WriteLine($"[RESTORE] Returned '{slot.FileName}' back to Desktop.");
                }
            }
            catch { }
        }
        Win32.SHChangeNotify(Win32.SHCNE_UPDATEDIR, Win32.SHCNF_PATHW | Win32.SHCNF_FLUSH, _desktopDir, IntPtr.Zero);
    }

    public void Dispose()
    {
        RestoreAllHiddenFiles();
        for (int i = 0; i < FileCount; i++)
        {
            if (FileTextureLoaded[i])
            {
                Raylib.UnloadTexture(FileTextures[i]);
                FileTextureLoaded[i] = false;
            }
        }
        if (CloseBtnTexLoaded)
        {
            Raylib.UnloadTexture(CloseBtnTexture);
            CloseBtnTexLoaded = false;
        }
    }
}
