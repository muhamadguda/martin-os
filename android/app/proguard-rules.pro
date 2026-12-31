# The code scanner makes these by name. Its own rule keeps the classes, but since Android's build tools 9 not how they are made,
# and then the app closes as soon as the scanner opens.
-keep class * implements com.google.firebase.components.ComponentRegistrar { <init>(); }
# Gemma's engine is native code that finds its other half by name.
-keep class com.google.ai.edge.litertlm.** { *; }
