using System.Diagnostics;

namespace AgentVoice.Desktop;

internal sealed class AgentVoiceApplicationContext : ApplicationContext
{
    private readonly TtsServiceController _service = new();
    private readonly DesktopSettingsStore _settingsStore = new();
    private readonly DesktopSettings _settings;
    private readonly NotifyIcon _tray;
    private CompanionForm? _companion;
    private readonly ToolStripMenuItem _clickThrough;
    private readonly System.Windows.Forms.Timer _healthTimer;
    private bool _autoManage = true;
    private bool _healthCheckRunning;
    private bool _exiting;
    private string _playbackState = "idle";

    private readonly ToolStripMenuItem _autoStart;
    private readonly ToolStripMenuItem _visibility;
    private readonly ToolStripMenuItem _compactWhenIdle;
    private readonly ToolStripMenuItem _scaleMenu;
    private readonly ToolStripMenuItem _opacityMenu;

    public AgentVoiceApplicationContext(bool background)
    {
        _settings = _settingsStore.Load();
        _clickThrough = new ToolStripMenuItem("Пропускать клики", null, (_, _) => ToggleClickThrough())
        {
            CheckOnClick = true,
            Checked = _settings.ClickThrough,
        };
        _autoStart = new ToolStripMenuItem("Запускать вместе с Windows", null, (_, _) => ToggleAutoStart())
        {
            CheckOnClick = true,
            Checked = _settings.AutoStart,
        };
        _visibility = new ToolStripMenuItem("Показать окно голоса", null, async (_, _) => await ToggleVisibilityAsync());
        _compactWhenIdle = new ToolStripMenuItem("Компактно, когда молчит", null, (_, _) => ToggleCompactWhenIdle())
        {
            CheckOnClick = true,
            Checked = _settings.CompactWhenIdle,
        };
        _scaleMenu = BuildChoiceMenu("Размер", new[] { 80, 100, 120 }, _settings.PresenceScalePercent, SetScale);
        _opacityMenu = BuildChoiceMenu("Прозрачность", new[] { 70, 85, 100 }, _settings.OpacityPercent, SetOpacity);
        var menu = new ContextMenuStrip();
        menu.Items.Add(_visibility);
        menu.Items.Add("Открыть консоль", null, async (_, _) => await OpenConsoleAsync());
        menu.Items.Add(_clickThrough);
        menu.Items.Add(_compactWhenIdle);
        menu.Items.Add(_scaleMenu);
        menu.Items.Add(_opacityMenu);
        menu.Items.Add(_autoStart);
        menu.Items.Add(new ToolStripSeparator());
        menu.Items.Add("Перезапустить голос", null, async (_, _) => await RestartAsync());
        menu.Items.Add("Остановить голос", null, async (_, _) => await StopManagedAsync());
        menu.Items.Add(new ToolStripSeparator());
        ToolStripMenuItem update = new("Проверить обновления");
        update.Click += async (_, _) =>
        {
            update.Enabled = false;
            try { await GuardAsync(CheckUpdatesAsync); }
            finally { if (!update.IsDisposed) update.Enabled = true; }
        };
        menu.Items.Add(update);
        menu.Items.Add("Выход", null, async (_, _) => await ExitAsync());

        _tray = new NotifyIcon
        {
            Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath),
            Text = "AgentVoice",
            Visible = true,
            ContextMenuStrip = menu,
        };
        _tray.DoubleClick += async (_, _) => await ShowCompanionAsync();
        _healthTimer = new System.Windows.Forms.Timer { Interval = 5000 };
        _healthTimer.Tick += async (_, _) => await HealthTickAsync();
        _healthTimer.Start();
        _ = background || !_settings.StartVisible ? EnsureBackgroundAsync() : ShowCompanionAsync();
        if (Environment.GetEnvironmentVariable("AGENT_VOICE_UPDATE_READY") is string marker)
        {
            Environment.SetEnvironmentVariable("AGENT_VOICE_UPDATE_READY", null);
            _ = GuardAsync(async () =>
            {
                await _service.EnsureStartedAsync();
                File.WriteAllText(marker, "ready");
            });
        }
    }

    private async Task CheckUpdatesAsync()
    {
        var root = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "..", ".."));
        var start = new ProcessStartInfo(Path.Combine(root, ".venv", "Scripts", "python.exe"))
        {
            CreateNoWindow = true, UseShellExecute = false, RedirectStandardOutput = true,
            WorkingDirectory = root,
        };
        var version = typeof(AgentVoiceApplicationContext).Assembly.GetName().Version!.ToString(3);
        foreach (var arg in new[] { "-I", Path.Combine(root, "windows", "update.py"), "prepare", root, "v" + version })
            start.ArgumentList.Add(arg);
        using var check = Process.Start(start)!;
        var result = await check.StandardOutput.ReadToEndAsync();
        await check.WaitForExitAsync();
        if (check.ExitCode != 0 || string.IsNullOrWhiteSpace(result)) return;
        var paths = System.Text.Json.JsonSerializer.Deserialize<string[]>(result)!;
        var folder = paths[0];
        start = new ProcessStartInfo(paths[1]) { UseShellExecute = false, CreateNoWindow = true, WorkingDirectory = folder };
        foreach (var arg in new[] { "-I", Path.Combine(folder, "update.py"), "apply", root, Environment.ProcessId.ToString() })
            start.ArgumentList.Add(arg);
        await _service.DrainAsync();
        try
        {
            while (_playbackState == "playing" || _playbackState == "settling") await Task.Delay(250);
            using var worker = Process.Start(start)!;
            for (int i = 0; i < 100 && !worker.HasExited; i++)
            {
                if (File.Exists(Path.Combine(folder, "waiting"))) { await ExitAsync(); return; }
                await Task.Delay(100);
            }
            throw new InvalidOperationException("Не удалось запустить обновление.");
        }
        finally { if (_service.OwnsService) await _service.ResumeAsync(); }
    }

    private async Task EnsureBackgroundAsync()
    {
        await GuardAsync(_service.EnsureStartedAsync);
        UpdateVisibilityLabel();
    }

    private async Task ShowCompanionAsync()
    {
        await GuardAsync(async () =>
        {
            await _service.EnsureStartedAsync();
            if (_companion is null)
            {
                _companion = new CompanionForm(_service.CompanionUri, _settings);
                _companion.VisibleChanged += (_, _) =>
                {
                    if (_exiting) return;
                    _settings.StartVisible = _companion.Visible;
                    SaveSettings();
                    UpdateVisibilityLabel();
                };
                _companion.PlaybackStateChanged += (_, state) =>
                {
                    _playbackState = state;
                    _tray.Text = state switch
                    {
                        "playing" => "AgentVoice · говорит",
                        "settling" => "AgentVoice · заканчивает реплику",
                        _ => "AgentVoice · голос подключён",
                    };
                };
                _companion.BoundsCommitted += (_, _) => CaptureWindowSettings();
            }
            _companion.SetClickThrough(_clickThrough.Checked);
            _companion.SetCompactWhenIdle(_compactWhenIdle.Checked);
            _companion.SetPresenceScale(_settings.PresenceScalePercent);
            _companion.SetPresenceOpacity(_settings.OpacityPercent);
            _companion.Show();
            _companion.Activate();
            UpdateVisibilityLabel();
        });
    }

    private async Task ToggleVisibilityAsync()
    {
        if (_companion?.Visible == true)
        {
            CaptureWindowSettings();
            _companion.Hide();
            UpdateVisibilityLabel();
            return;
        }
        await ShowCompanionAsync();
    }

    private async Task OpenConsoleAsync()
    {
        await GuardAsync(async () =>
        {
            await _service.EnsureStartedAsync();
            Process.Start(new ProcessStartInfo(_service.ConsoleUri.ToString()) { UseShellExecute = true });
        });
    }

    private void ToggleClickThrough()
    {
        _companion?.SetClickThrough(_clickThrough.Checked);
        _settings.ClickThrough = _clickThrough.Checked;
        SaveSettings();
    }

    private void ToggleAutoStart()
    {
        try
        {
            AutoStartManager.SetEnabled(_autoStart.Checked);
            _settings.AutoStart = _autoStart.Checked;
            SaveSettings();
        }
        catch (Exception error)
        {
            _autoStart.Checked = !_autoStart.Checked;
            _tray.ShowBalloonTip(5000, "AgentVoice", error.Message, ToolTipIcon.Error);
        }
    }

    private void ToggleCompactWhenIdle()
    {
        _settings.CompactWhenIdle = _compactWhenIdle.Checked;
        _companion?.SetCompactWhenIdle(_compactWhenIdle.Checked);
        SaveSettings();
    }

    private static ToolStripMenuItem BuildChoiceMenu(
        string title, IEnumerable<int> choices, int current, Action<int> select)
    {
        var menu = new ToolStripMenuItem(title);
        foreach (var choice in choices)
        {
            var item = new ToolStripMenuItem($"{choice}%")
            {
                Tag = choice,
                Checked = choice == current,
            };
            item.Click += (_, _) =>
            {
                foreach (ToolStripMenuItem sibling in menu.DropDownItems) sibling.Checked = false;
                item.Checked = true;
                select(choice);
            };
            menu.DropDownItems.Add(item);
        }
        return menu;
    }

    private void SetScale(int percent)
    {
        _settings.PresenceScalePercent = percent;
        _companion?.SetPresenceScale(percent);
        SaveSettings();
    }

    private void SetOpacity(int percent)
    {
        _settings.OpacityPercent = percent;
        _companion?.SetPresenceOpacity(percent);
        SaveSettings();
    }

    private async Task RestartAsync()
    {
        _autoManage = true;
        await GuardAsync(async () =>
        {
            await _service.StopAsync();
            await _service.EnsureStartedAsync();
            _companion?.Hide();
            _companion?.Dispose();
            _companion = null;
            await ShowCompanionAsync();
        });
    }

    private async Task StopManagedAsync()
    {
        _autoManage = false;
        await GuardAsync(_service.StopAsync);
        _tray.Text = "AgentVoice · голос остановлен";
    }

    private async Task HealthTickAsync()
    {
        if (!_autoManage || _healthCheckRunning) return;
        _healthCheckRunning = true;
        try
        {
            if (!await _service.IsReadyAsync()) await _service.EnsureStartedAsync();
            if (_playbackState == "idle") _tray.Text = "AgentVoice · голос подключён";
        }
        catch (Exception error)
        {
            _tray.Text = "AgentVoice · голос недоступен";
            _tray.ShowBalloonTip(4000, "AgentVoice", error.Message, ToolTipIcon.Warning);
        }
        finally { _healthCheckRunning = false; }
    }

    private void UpdateVisibilityLabel()
    {
        _visibility.Text = _companion?.Visible == true ? "Скрыть окно голоса" : "Показать окно голоса";
    }

    private void CaptureWindowSettings()
    {
        if (_companion is null) return;
        var bounds = _companion.CaptureBounds();
        _settings.HasBounds = true;
        _settings.X = bounds.X;
        _settings.Y = bounds.Y;
        _settings.Width = bounds.Width;
        _settings.Height = bounds.Height;
        _settings.ClickThrough = _clickThrough.Checked;
        _settings.StartVisible = _companion.Visible;
        SaveSettings();
    }

    private void SaveSettings()
    {
        try { _settingsStore.Save(_settings); }
        catch (IOException) { }
        catch (UnauthorizedAccessException) { }
    }

    private async Task GuardAsync(Func<Task> action)
    {
        try { await action(); }
        catch (Exception error)
        {
            _tray.ShowBalloonTip(5000, "AgentVoice", error.Message, ToolTipIcon.Error);
        }
    }

    private async Task ExitAsync()
    {
        _exiting = true;
        CaptureWindowSettings();
        _healthTimer.Stop();
        _healthTimer.Dispose();
        _autoManage = false;
        _tray.Text = "AgentVoice · завершение";
        try { await _service.StopAsync(); }
        catch (InvalidOperationException) { }
        _companion?.Dispose();
        _tray.Visible = false;
        _tray.Dispose();
        ExitThread();
    }
}
