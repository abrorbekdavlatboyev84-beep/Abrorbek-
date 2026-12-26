package uz.abror.ai;
public final class Shared {
    public static volatile Client client;
    public static volatile String status="Avval xavfsiz serverga juftlang.", transcript="", reply="", role="jarvis";
    public static volatile boolean running=false, busy=false;
    private Shared(){}
}
