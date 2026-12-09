using System.Text.Json;

namespace AgentVoice.Desktop;

internal sealed class DesktopSettings
{
    [System.Text.Json.Serialization.JsonExtensionData]
    public Dictionary<string, JsonElement>? AdditionalSettings { get; set; }

    public bool HasBounds { get; set; }
    public int X { get; set; }
    public int Y { get; set; }
    public int Width { get; set; } = 760;
    public int Height { get; set; } = 330;
    public bool ClickThrough { get; set; }
    public bool AutoStart { get; set; }
    public bool StartVisible { get; set; } = true;
    public bool CompactWhenIdle { get; set; } = true;
    public int PresenceScalePercent { get; set; } = 100;
    public int OpacityPercent { get; set; } = 100;
}

internal sealed class DesktopSettingsStore
{
    private static readonly JsonSerializerOptions JsonOptions = new() { WriteIndented = true };
    private readonly string _directory = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "AgentVoice");
    private string Pathname => Path.Combine(_directory, "settings.json");

    public DesktopSettings Load()
    {
        try
        {
            return File.Exists(Pathname)
                ? JsonSerializer.Deserialize<DesktopSettings>(File.ReadAllText(Pathname)) ?? new()
                : new();
        }
        catch (JsonException) { return new(); }
        catch (IOException) { return new(); }
    }

    public void Save(DesktopSettings settings)
    {
        Directory.CreateDirectory(_directory);
        var temporary = Pathname + ".tmp";
        File.WriteAllText(temporary, JsonSerializer.Serialize(settings, JsonOptions));
        File.Move(temporary, Pathname, true);
    }
}
