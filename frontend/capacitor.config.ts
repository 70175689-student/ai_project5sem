import type { CapacitorConfig } from "@capacitor/cli";

const config: CapacitorConfig = {
  appId: "com.classmateai.app",
  appName: "Classmate AI",
  webDir: "dist",
  server: {
    androidScheme: "https",
  },
};

export default config;
