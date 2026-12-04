import { Link } from "expo-router";
import { View } from "react-native";

import { Heading, Text } from "@/components/Text";
import { Title } from "@/components/Title";
import { colors, space } from "@/theme";

export default function NotFound() {
  return (
    <View style={{ flex: 1, alignItems: "center", justifyContent: "center", padding: space.xl, gap: space.md, backgroundColor: colors.paper }} role="main">
      <Title>Page not found</Title>
      <Heading level={1}>This page does not exist</Heading>
      <Text>The link may be out of date.</Text>
      <Link href="/" style={{ color: colors.accentDeep, textDecorationLine: "underline", fontSize: 16 }}>
        Go to your projects
      </Link>
    </View>
  );
}
