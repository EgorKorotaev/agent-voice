using System.Diagnostics;
using System.Net.Http.Json;
using System.Text.Json;

namespace AgentVoice.Desktop;

internal sealed class TtsServiceController
{
    private readonly HttpClient _http = new() { Timeout = TimeSpan.FromSeconds(2) };
    private readonly SemaphoreSlim _lifecycle = new(1, 1);
    private Process? _sidecar;
    public Uri ConsoleUri { get; } = new("http://127.0.0.1:18765/");
    public Uri CompanionUri => new(ConsoleUri, "?view=companion");
    public bool OwnsService => _sidecar is { HasExited: false };

    public async Task<bool> IsReadyAsync()
    {
        try
        {
            using var response = await _http.GetAsync(new Uri(ConsoleUri, "health"));
            response.EnsureSuccessStatusCode();
            var health = await response.Content.ReadFromJsonAsync<JsonElement>();
            if (!health.TryGetProperty("service", out var service) || service.GetString() != "agent-voice")
                throw new InvalidOperationException("Port 18765 is occupied by a different service.");
            if (health.GetProperty("status").GetString() == "model-missing")
                throw new InvalidOperationException("Run setup.ps1 or set AGENT_VOICE_MODEL to the Silero model file.");
            return health.GetProperty("status").GetString() == "ready";
        }
        catch (HttpRequestException e) when (e.StatusCode is null) { return false; }
        catch (TaskCanceledException) { return false; }
    }

    private static string FindPython()
    {
        var python = Environment.GetEnvironmentVariable("AGENT_VOICE_PYTHON");
        if (!string.IsNullOrEmpty(python)) return python;
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir is not null; dir = dir.Parent)
        {
            var candidate = Path.Combine(dir.FullName, ".venv", "Scripts", "python.exe");
            if (File.Exists(candidate)) return candidate;
        }
        throw new FileNotFoundException("Run setup.ps1 or set AGENT_VOICE_PYTHON to the installed Python executable.");
    }

    public async Task EnsureStartedAsync()
    {
        await _lifecycle.WaitAsync();
        try
        {
            if (await IsReadyAsync()) return;
            if (!OwnsService)
            {
                _sidecar?.Dispose();
                var start = new ProcessStartInfo(FindPython()) { UseShellExecute = false, CreateNoWindow = true };
                start.Environment["AGENT_VOICE_UPDATE_TOKEN"] = _updateToken;
                start.ArgumentList.Add("-m");
                start.ArgumentList.Add("agent_voice.server");
                _sidecar = Process.Start(start) ?? throw new InvalidOperationException("Cannot start voice service.");
            }
            for (var attempt = 0; attempt < 60 && OwnsService; attempt++)
            {
                await Task.Delay(500);
                if (await IsReadyAsync()) return;
            }
            throw new InvalidOperationException("Voice service did not start. Run .venv\\Scripts\\agent-voice.exe for diagnostics.");
        }
        finally { _lifecycle.Release(); }
    }

    private readonly string _updateToken = Guid.NewGuid().ToString();
    public async Task DrainAsync()
    {
        if (!OwnsService)
        {
            if (await IsReadyAsync()) throw new InvalidOperationException("Сначала остановите отдельно запущенный голосовой сервис.");
            return;
        }
        await MaintenanceAsync("drain");
    }

    public Task ResumeAsync() => MaintenanceAsync("resume");

    private async Task MaintenanceAsync(string operation)
    {
        using var client = new HttpClient { Timeout = Timeout.InfiniteTimeSpan };
        client.DefaultRequestHeaders.Add("X-Agent-Voice-Update", _updateToken);
        using var response = await client.PostAsync(new Uri(ConsoleUri, "api/update/" + operation), null);
        response.EnsureSuccessStatusCode();
    }

    public async Task StopAsync()
    {
        await _lifecycle.WaitAsync();
        try
        {
            if (_sidecar is null) return;
            if (!_sidecar.HasExited)
            {
                _sidecar.Kill(entireProcessTree: true);
                await _sidecar.WaitForExitAsync();
            }
            _sidecar.Dispose();
            _sidecar = null;
        }
        finally { _lifecycle.Release(); }
    }
}
