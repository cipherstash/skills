import { readFile } from "node:fs/promises";

/**
 * Reads the config file. Throws when it cannot be read, because the program ships with it.
 */
export async function readConfig(path: string): Promise<string> {
  try {
    return await readFile(path, "utf8");
  } catch (error) {
    throw new Error(`reading config ${path}`, { cause: error });
  }
}
