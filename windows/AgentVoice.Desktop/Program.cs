namespace AgentVoice.Desktop;

internal static class Program
{
    [STAThread]
    private static void Main()
    {
        using var singleInstance = new Mutex(
            initiallyOwned: true,
            name: @"Local\AgentVoice.Desktop",
            createdNew: out var createdNew);
        if (!createdNew)
        {
            MessageBox.Show(
                "AgentVoice Desktop is already running in the notification area.",
                "AgentVoice",
                MessageBoxButtons.OK,
                MessageBoxIcon.Information);
            return;
        }
        ApplicationConfiguration.Initialize();
        var background = Environment.GetCommandLineArgs().Any(
            argument => argument.Equals("--background", StringComparison.OrdinalIgnoreCase));
        Application.Run(new AgentVoiceApplicationContext(background));
    }
}
