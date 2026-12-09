using System.Runtime.InteropServices;
using System.Text.Json;
using System.Diagnostics;
using System.Drawing.Drawing2D;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace AgentVoice.Desktop;

internal sealed class CompanionForm : Form
{
    private const int GwlExStyle = -20;
    private const int WsExTransparent = 0x20;
    private const int WmExitSizeMove = 0x0232;
    private static readonly Color TransparentKey = Color.FromArgb(1, 2, 3);
    private readonly WebView2 _web = new()
    {
        Dock = DockStyle.Fill,
        DefaultBackgroundColor = Color.Transparent,
    };
    private Rectangle _expandedBounds;
    private string _playbackState = "idle";
    private readonly System.Windows.Forms.Timer _boundsAnimation = new() { Interval = 15 };
    private readonly Stopwatch _animationClock = new();
    private Rectangle _animationFrom;
    private Rectangle _animationTo;
    private const double AnimationMilliseconds = 280;

    public CompanionForm(Uri uri, DesktopSettings settings)
    {
        Text = "AgentVoice";
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        ClientSize = new Size(Math.Max(420, settings.Width), Math.Max(220, settings.Height));
        StartPosition = FormStartPosition.Manual;
        Location = settings.HasBounds && IsVisibleOnAnyScreen(settings.X, settings.Y, Width, Height)
            ? new Point(settings.X, settings.Y)
            : new Point(
                Math.Max(0, Screen.PrimaryScreen!.WorkingArea.Right - Width - 24),
                Math.Max(0, Screen.PrimaryScreen.WorkingArea.Bottom - Height - 24));
        _expandedBounds = new Rectangle(Location, ClientSize);
        CompactWhenIdle = settings.CompactWhenIdle;
        PresenceScalePercent = Math.Clamp(settings.PresenceScalePercent, 80, 120);
        Opacity = Math.Clamp(settings.OpacityPercent, 60, 100) / 100d;
        FormBorderStyle = FormBorderStyle.None;
        ShowInTaskbar = false;
        TopMost = true;
        BackColor = TransparentKey;
        TransparencyKey = TransparentKey;
        Controls.Add(_web);
        _boundsAnimation.Tick += (_, _) => AnimateBoundsTick();
        Load += async (_, _) =>
        {
            var webEnvironment = await CoreWebView2Environment.CreateAsync(
                options: new CoreWebView2EnvironmentOptions(
                    "--autoplay-policy=no-user-gesture-required"));
            await _web.EnsureCoreWebView2Async(webEnvironment);
            _web.CoreWebView2.Settings.AreDevToolsEnabled = false;
            _web.CoreWebView2.Settings.AreDefaultContextMenusEnabled = false;
            _web.CoreWebView2.NavigationCompleted += (_, _) => PushRendererSettings();
            _web.CoreWebView2.WebMessageReceived += (_, message) =>
            {
                using var payload = JsonDocument.Parse(message.WebMessageAsJson);
                var type = payload.RootElement.TryGetProperty("type", out var value)
                    ? value.GetString()
                    : null;
                if (type == "drag-request" && !ClickThrough) BeginWindowDrag();
                if (type == "renderer-ready") SetPlaybackState("idle");
                if (type == "playback-state" && payload.RootElement.TryGetProperty("value", out var state))
                    SetPlaybackState(state.GetString() ?? "unknown");
            };
            _web.CoreWebView2.Navigate(uri.ToString());
        };
        FormClosing += (_, args) =>
        {
            if (args.CloseReason != CloseReason.ApplicationExitCall)
            {
                args.Cancel = true;
                Hide();
            }
        };
    }

    public bool ClickThrough { get; private set; }
    public bool CompactWhenIdle { get; private set; }
    public int PresenceScalePercent { get; private set; }
    public event EventHandler<string>? PlaybackStateChanged;
    public event EventHandler? BoundsCommitted;

    public Rectangle CaptureBounds()
    {
        if (!IsCompact) return new Rectangle(Location, ClientSize);
        return new Rectangle(
            Right - _expandedBounds.Width,
            Bottom - _expandedBounds.Height,
            _expandedBounds.Width,
            _expandedBounds.Height);
    }

    public void SetClickThrough(bool enabled)
    {
        var style = GetWindowLong(Handle, GwlExStyle);
        SetWindowLong(Handle, GwlExStyle,
            enabled ? style | WsExTransparent : style & ~WsExTransparent);
        ClickThrough = enabled;
    }

    public void SetCompactWhenIdle(bool enabled)
    {
        CompactWhenIdle = enabled;
        PushRendererSettings();
        ApplyPresentationSize();
    }

    public void SetPresenceScale(int percent)
    {
        PresenceScalePercent = Math.Clamp(percent, 80, 120);
        PushRendererSettings();
        ApplyPresentationSize();
    }

    public void SetPresenceOpacity(int percent) => Opacity = Math.Clamp(percent, 60, 100) / 100d;

    private void PushRendererSettings()
    {
        if (_web.CoreWebView2 is null) return;
        _web.CoreWebView2.PostWebMessageAsJson(JsonSerializer.Serialize(new
        {
            type = "settings",
            compactWhenIdle = CompactWhenIdle,
            presenceScale = PresenceScalePercent / 100d,
        }));
    }

    private bool IsCompact => CompactWhenIdle && _playbackState == "idle";

    private void SetPlaybackState(string state)
    {
        if (_playbackState == state) return;
        if (!IsCompact) _expandedBounds = new Rectangle(Location, ClientSize);
        _playbackState = state;
        ApplyPresentationSize();
        PlaybackStateChanged?.Invoke(this, state);
    }

    private void ApplyPresentationSize()
    {
        if (!IsCompact) SetWindowRegion(round: false);
        var right = Right;
        var bottom = Bottom;
        var compactEdge = (int)Math.Round(184 * PresenceScalePercent / 100d);
        var desired = IsCompact ? new Size(compactEdge, compactEdge) : _expandedBounds.Size;
        AnimateTo(ClampToScreen(new Rectangle(
            right - desired.Width,
            bottom - desired.Height,
            desired.Width,
            desired.Height)));
    }

    private Rectangle ClampToScreen(Rectangle bounds)
    {
        var screen = Screen.FromRectangle(bounds).WorkingArea;
        return new Rectangle(
            Math.Clamp(bounds.Left, screen.Left, Math.Max(screen.Left, screen.Right - bounds.Width)),
            Math.Clamp(bounds.Top, screen.Top, Math.Max(screen.Top, screen.Bottom - bounds.Height)),
            bounds.Width,
            bounds.Height);
    }

    private void AnimateTo(Rectangle target)
    {
        _animationFrom = Bounds;
        _animationTo = target;
        _animationClock.Restart();
        _boundsAnimation.Start();
    }

    private void AnimateBoundsTick()
    {
        var progress = Math.Clamp(_animationClock.Elapsed.TotalMilliseconds / AnimationMilliseconds, 0, 1);
        var eased = 1 - Math.Pow(1 - progress, 3);
        Bounds = new Rectangle(
            Interpolate(_animationFrom.X, _animationTo.X, eased),
            Interpolate(_animationFrom.Y, _animationTo.Y, eased),
            Interpolate(_animationFrom.Width, _animationTo.Width, eased),
            Interpolate(_animationFrom.Height, _animationTo.Height, eased));
        if (progress < 1) return;
        _boundsAnimation.Stop();
        _animationClock.Stop();
        Bounds = _animationTo;
        SetWindowRegion(round: IsCompact);
    }

    private static int Interpolate(int from, int to, double progress) =>
        (int)Math.Round(from + ((to - from) * progress));

    private void SetWindowRegion(bool round)
    {
        var previous = Region;
        if (!round)
        {
            Region = null;
            previous?.Dispose();
            return;
        }
        using var path = new GraphicsPath();
        path.AddEllipse(ClientRectangle);
        Region = new Region(path);
        previous?.Dispose();
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing)
        {
            _boundsAnimation.Stop();
            _boundsAnimation.Dispose();
        }
        base.Dispose(disposing);
    }

    private void BeginWindowDrag()
    {
        ReleaseCapture();
        SendMessage(Handle, 0xA1, 0x2, 0);
    }

    protected override void WndProc(ref Message message)
    {
        base.WndProc(ref message);
        if (message.Msg != WmExitSizeMove) return;
        SnapToNearbyEdge();
        if (!IsCompact) _expandedBounds = new Rectangle(Location, ClientSize);
        BoundsCommitted?.Invoke(this, EventArgs.Empty);
    }

    private void SnapToNearbyEdge()
    {
        const int threshold = 28;
        var area = Screen.FromRectangle(Bounds).WorkingArea;
        var x = Left;
        var y = Top;
        if (Math.Abs(Left - area.Left) <= threshold) x = area.Left;
        else if (Math.Abs(Right - area.Right) <= threshold) x = area.Right - Width;
        if (Math.Abs(Top - area.Top) <= threshold) y = area.Top;
        else if (Math.Abs(Bottom - area.Bottom) <= threshold) y = area.Bottom - Height;
        Location = new Point(x, y);
    }

    private static bool IsVisibleOnAnyScreen(int x, int y, int width, int height)
    {
        var bounds = new Rectangle(x, y, width, height);
        return Screen.AllScreens.Any(screen => Rectangle.Intersect(screen.WorkingArea, bounds).Width >= 80);
    }

    [DllImport("user32.dll")]
    private static extern int GetWindowLong(IntPtr window, int index);

    [DllImport("user32.dll")]
    private static extern int SetWindowLong(IntPtr window, int index, int value);

    [DllImport("user32.dll")]
    private static extern bool ReleaseCapture();

    [DllImport("user32.dll")]
    private static extern IntPtr SendMessage(IntPtr window, int message, int wParam, int lParam);
}
